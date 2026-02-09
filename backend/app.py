"""
Noon SFTP Connector SaaS - Main Flask Application.
Provides API for managing SFTP users, syncing data with Noon.
"""

import os
import logging
from datetime import datetime
from flask import Flask, request, jsonify, Blueprint
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash

from config import config
from models import db, User, SyncLog
from sftpgo_client import SFTPGoClient, get_sftpgo_client
from noon_processor import NoonCSVProcessor
from webhook_handler import create_webhook_blueprint

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = config.SECRET_KEY
app.config['SQLALCHEMY_DATABASE_URI'] = config.DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Enable CORS
CORS(app, origins=config.CORS_ORIGINS)

# Initialize database
db.init_app(app)

# Initialize SFTPGo client
sftpgo_client = get_sftpgo_client()

# Register webhook blueprint
app.register_blueprint(create_webhook_blueprint(app))

# Initialize Noon processor
noon_processor = NoonCSVProcessor()


# ========================
# Health Check Endpoints
# ========================

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'ok',
        'service': 'noon-sftp-connector',
        'timestamp': datetime.utcnow().isoformat()
    })


@app.route('/health/detailed', methods=['GET'])
def detailed_health():
    """Detailed health check with dependencies."""
    sftpgo_healthy = sftpgo_client.health_check()
    
    return jsonify({
        'status': 'ok' if sftpgo_healthy else 'degraded',
        'service': 'noon-sftp-connector',
        'dependencies': {
            'sftpgo': 'healthy' if sftpgo_healthy else 'unhealthy'
        },
        'timestamp': datetime.utcnow().isoformat()
    })


# ========================
# User Management Endpoints
# ========================

user_bp = Blueprint('users', __name__)


@user_bp.route('/api/users/provision', methods=['POST'])
def provision_user():
    """
    Provision a new SFTP user for a Google Sheet.
    
    Request body:
    {
        "sheet_id": "abc123",
        "sheet_name": "My Noon Sheet",
        "region": "sa"
    }
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Request body required'}), 400
    
    sheet_id = data.get('sheet_id')
    sheet_name = data.get('sheet_name', '')
    region = data.get('region', 'sa')
    
    if not sheet_id:
        return jsonify({'error': 'sheet_id is required'}), 400
    
    # Check if user already exists
    existing = User.query.filter_by(sheet_id=sheet_id, is_active=True).first()
    if existing:
        return jsonify({
            'error': 'User already provisioned',
            'user': existing.to_dict(include_credentials=True)
        }), 409
    
    # Generate SFTP credentials
    username = f"{config.SFTP_USER_PREFIX}{sheet_id[:16].lower()}"
    password = User.set_password(password=None)
    plain_password = User.set_password.__code__.co_consts  # This won't work, using simpler approach
    
    import uuid
    plain_password = str(uuid.uuid4())[:16]
    password_hash = generate_password_hash(plain_password)
    
    try:
        # Create SFTPGo user
        virtual_folders = [
            {
                'name': 'inbound',
                'path': f'/var/lib/sftpgo/data/{username}/inbound',
                'permissions': ['*'],
                'quota_size': 100 * 1024 * 1024  # 100MB
            },
            {
                'name': 'outbound',
                'path': f'/var/lib/sftpgo/data/{username}/outbound',
                'permissions': ['*'],
                'quota_size': 50 * 1024 * 1024  # 50MB
            }
        ]
        
        sftpgo_user = sftpgo_client.create_user(
            username=username,
            password=plain_password,
            virtual_folders=virtual_folders,
            permissions=['*']
        )
        
        # Create database user
        user = User(
            sheet_id=sheet_id,
            sheet_name=sheet_name,
            sftp_username=username,
            sftp_password_hash=password_hash,
            sftp_password_plain=plain_password,
            region=region,
            is_active=True
        )
        
        db.session.add(user)
        db.session.commit()
        
        logger.info(f"Provisioned user: {username} for sheet: {sheet_id}")
        
        return jsonify({
            'success': True,
            'user': user.to_dict(include_credentials=True),
            'sftpgo_user': sftpgo_user
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to provision user: {e}")
        return jsonify({'error': str(e)}), 500


@user_bp.route('/api/users/<sheet_id>', methods=['GET'])
def get_user(sheet_id):
    """Get user by sheet ID."""
    user = User.query.filter_by(sheet_id=sheet_id, is_active=True).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify(user.to_dict())


@user_bp.route('/api/users/<sheet_id>/credentials', methods=['GET'])
def get_credentials(sheet_id):
    """Get SFTP credentials for a user."""
    user = User.query.filter_by(sheet_id=sheet_id, is_active=True).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    region_config = config.NOON_REGIONS.get(user.region, config.NOON_REGIONS['sa'])
    
    return jsonify({
        'sheet_id': user.sheet_id,
        'sheet_name': user.sheet_name,
        'region': user.region,
        'region_name': region_config['name'],
        'sftp_credentials': {
            'host': config.SFTPGO_BASE_URL.replace('/api/v2', '').replace('http://', '').replace('https://', ''),
            'port': 22,
            'username': user.sftp_username,
            'password': user.get_password_plain(),
            'directory_inbound': '/inbound',
            'directory_outbound': '/outbound'
        },
        'noon_config': region_config
    })


@user_bp.route('/api/users/<sheet_id>', methods=['DELETE'])
def deactivate_user(sheet_id):
    """Deactivate a user."""
    user = User.query.filter_by(sheet_id=sheet_id, is_active=True).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    try:
        # Deactivate in SFTPGo
        sftpgo_client.deactivate_user(user.sftp_username)
        
        # Deactivate in database
        user.is_active = False
        db.session.commit()
        
        logger.info(f"Deactivated user: {user.sftp_username}")
        
        return jsonify({'success': True, 'message': 'User deactivated'})
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Failed to deactivate user: {e}")
        return jsonify({'error': str(e)}), 500


@user_bp.route('/api/users/<sheet_id>', methods=['PATCH'])
def update_user(sheet_id):
    """Update user settings."""
    data = request.get_json()
    user = User.query.filter_by(sheet_id=sheet_id, is_active=True).first()
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    if 'sheet_name' in data:
        user.sheet_name = data['sheet_name']
    
    if 'region' in data:
        user.region = data['region']
    
    db.session.commit()
    
    return jsonify({'success': True, 'user': user.to_dict()})


# Register user blueprint
app.register_blueprint(user_bp)


# ========================
# Sync Endpoints
# ========================

sync_bp = Blueprint('sync', __name__)


@sync_bp.route('/api/sync/outbound', methods=['POST'])
def sync_outbound():
    """
    Export data to Noon (outbound sync).
    
    Request body:
    {
        "sheet_id": "abc123",
        "data": [...],  // CSV data as list of dicts
        "file_type": "inventory"  // or "price"
    }
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Request body required'}), 400
    
    sheet_id = data.get('sheet_id')
    csv_data = data.get('data', [])
    file_type = data.get('file_type', 'inventory')
    
    if not sheet_id:
        return jsonify({'error': 'sheet_id is required'}), 400
    
    # Get user
    user = User.query.filter_by(sheet_id=sheet_id, is_active=True).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    # Generate batch ID
    import uuid
    batch_id = str(uuid.uuid4())
    
    try:
        # Generate CSV
        csv_content = noon_processor.generate_csv(csv_data)
        file_name = noon_processor.generate_filename(file_type)
        file_path = f'/outbound/{file_name}'
        
        # Upload to SFTP
        sftpgo_client.upload_file(
            username=user.sftp_username,
            path=file_path,
            content=csv_content.encode('utf-8')
        )
        
        # Create sync log
        sync_log = SyncLog(
            batch_id=batch_id,
            user_id=user.id,
            sync_type='outbound',
            status='processing',
            direction='to_noon',
            file_name=file_name,
            file_path=file_path,
            record_count=len(csv_data)
        )
        
        db.session.add(sync_log)
        db.session.commit()
        
        logger.info(f"Outbound sync created: {batch_id} - {file_name}")
        
        return jsonify({
            'success': True,
            'batch_id': batch_id,
            'file_name': file_name,
            'status': 'processing',
            'record_count': len(csv_data)
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Outbound sync failed: {e}")
        return jsonify({'error': str(e)}), 500


@sync_bp.route('/api/sync/inbound', methods=['POST'])
def sync_inbound():
    """
    Fetch orders from Noon (inbound sync).
    
    Request body:
    {
        "sheet_id": "abc123"
    }
    """
    data = request.get_json() or {}
    sheet_id = data.get('sheet_id')
    
    if not sheet_id:
        return jsonify({'error': 'sheet_id is required'}), 400
    
    # Get user
    user = User.query.filter_by(sheet_id=sheet_id, is_active=True).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    try:
        # List files in inbound directory
        files = sftpgo_client.list_files(user.sftp_username, '/inbound')
        
        # Filter for order files
        order_files = [f for f in files if 'order' in f.get('name', '').lower()]
        
        orders = []
        for file_info in order_files[:10]:  # Limit to 10 files
            try:
                content = sftpgo_client.download_file(
                    username=user.sftp_username,
                    path=f"/inbound/{file_info['name']}"
                )
                
                parsed_orders, errors = noon_processor.parse_noon_order_csv(content)
                orders.extend(parsed_orders)
                
                # Optionally delete processed file
                sftpgo_client.delete_file(user.sftp_username, f"/inbound/{file_info['name']}")
                
            except Exception as e:
                logger.error(f"Failed to process file {file_info['name']}: {e}")
                continue
        
        # Update user's last sync time
        user.last_sync_at = datetime.utcnow()
        db.session.commit()
        
        logger.info(f"Inbound sync: fetched {len(orders)} orders from {len(order_files)} files")
        
        return jsonify({
            'success': True,
            'orders_fetched': len(orders),
            'files_processed': len(order_files)
        })
        
    except Exception as e:
        logger.error(f"Inbound sync failed: {e}")
        return jsonify({'error': str(e)}), 500


@sync_bp.route('/api/sync/status/<batch_id>', methods=['GET'])
def get_sync_status(batch_id):
    """Get sync status by batch ID."""
    sync_log = SyncLog.query.filter_by(batch_id=batch_id).first()
    if not sync_log:
        return jsonify({'error': 'Batch not found'}), 404
    
    return jsonify({
        'batch_id': sync_log.batch_id,
        'status': sync_log.status,
        'sync_type': sync_log.sync_type,
        'direction': sync_log.direction,
        'file_name': sync_log.file_name,
        'record_count': sync_log.record_count,
        'error_message': sync_log.error_message,
        'created_at': sync_log.created_at.isoformat() if sync_log.created_at else None,
        'completed_at': sync_log.completed_at.isoformat() if sync_log.completed_at else None
    })


@sync_bp.route('/api/sync/logs/<sheet_id>', methods=['GET'])
def get_sync_logs(sheet_id):
    """Get sync logs for a user."""
    user = User.query.filter_by(sheet_id=sheet_id, is_active=True).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    limit = request.args.get('limit', 20, type=int)
    
    logs = SyncLog.query.filter_by(user_id=user.id)\
        .order_by(SyncLog.created_at.desc())\
        .limit(limit)\
        .all()
    
    return jsonify({
        'logs': [log.to_dict() for log in logs]
    })


# Register sync blueprint
app.register_blueprint(sync_bp)


# ========================
# Initialize Database
# ========================

with app.app_context():
    db.create_all()
    logger.info("Database initialized")


# ========================
# Main Entry Point
# ========================

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = config.DEBUG
    
    logger.info(f"Starting Noon SFTP Connector on port {port}")
    app.run(host='0.0.0.0', port=port, debug=debug)
