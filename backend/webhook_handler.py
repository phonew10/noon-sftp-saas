"""
SFTPGo Webhook Handler module.
Processes webhook events from SFTPGo for file operations.
"""

import logging
import hashlib
import hmac
import json
from datetime import datetime
from typing import Dict, Any, Optional, Callable
from functools import wraps

from config import config
from models import db, User, SyncLog, WebhookEvent

logger = logging.getLogger(__name__)


class WebhookHandler:
    """
    Handler for SFTPGo webhook events.
    Processes file operations and updates sync status.
    """

    # Supported event types
    EVENT_FILE_UPLOADED = 'file.uploaded'
    EVENT_FILE_DELETED = 'file.deleted'
    EVENT_USER_ADDED = 'user.added'
    EVENT_USER_DELETED = 'user.deleted'

    def __init__(self, secret: str = None):
        """
        Initialize the webhook handler.
        
        Args:
            secret: Webhook secret for signature verification
        """
        self.secret = secret or config.WEBHOOK_SECRET
        self.event_handlers: Dict[str, Callable] = {}
        self._register_default_handlers()

    def _register_default_handlers(self):
        """Register default event handlers."""
        self.register_handler(self.EVENT_FILE_UPLOADED, self._handle_file_uploaded)
        self.register_handler(self.EVENT_FILE_DELETED, self._handle_file_deleted)

    def register_handler(self, event_type: str, handler: Callable):
        """
        Register a handler for an event type.
        
        Args:
            event_type: Type of event
            handler: Handler function
        """
        self.event_handlers[event_type] = handler
        logger.info(f"Registered handler for event: {event_type}")

    def verify_signature(self, payload: str, signature: str) -> bool:
        """
        Verify webhook signature.
        
        Args:
            payload: Raw request body
            signature: Signature from header
        
        Returns:
            True if signature is valid
        """
        if not self.secret:
            return True  # Skip verification if no secret configured
        
        expected = hmac.new(
            self.secret.encode('utf-8'),
            payload.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, f"sha256={expected}")

    def process_event(self, event_type: str, event_data: Dict[str, Any], 
                      raw_payload: str = None) -> Dict[str, Any]:
        """
        Process a webhook event.
        
        Args:
            event_type: Type of event
            event_data: Event data
            raw_payload: Raw request body for signature verification
        
        Returns:
            Processing result
        """
        # Store event in database
        webhook_event = WebhookEvent(
            event_type=event_type,
            event_data=event_data,
            processed=False
        )
        
        # Extract user ID from event data
        username = event_data.get('username') or event_data.get('target_user')
        if username:
            user = User.query.filter_by(sftp_username=username, is_active=True).first()
            if user:
                webhook_event.user_id = user.id

        db.session.add(webhook_event)
        db.session.commit()

        # Get handler
        handler = self.event_handlers.get(event_type)
        if not handler:
            logger.warning(f"No handler for event type: {event_type}")
            webhook_event.processed = True
            db.session.commit()
            return {'status': 'ignored', 'reason': 'No handler'}

        try:
            # Process event
            result = handler(event_data, webhook_event)
            
            webhook_event.processed = True
            webhook_event.processed_at = datetime.utcnow()
            db.session.commit()
            
            logger.info(f"Processed event {event_type}: {result}")
            return {'status': 'success', 'result': result}
            
        except Exception as e:
            logger.error(f"Error processing event {event_type}: {e}")
            webhook_event.error_message = str(e)
            db.session.commit()
            return {'status': 'error', 'error': str(e)}

    def _handle_file_uploaded(self, event_data: Dict, webhook_event) -> Dict[str, Any]:
        """
        Handle file uploaded event.
        
        Args:
            event_data: Event data
            webhook_event: WebhookEvent record
        
        Returns:
            Processing result
        """
        path = event_data.get('path', '')
        username = event_data.get('username', '')
        
        logger.info(f"File uploaded: {path} by {username}")
        
        # Check if this is an order file from Noon
        if 'order' in path.lower() or path.startswith('/inbound/'):
            return self._handle_inbound_file(event_data, webhook_event)
        
        return {'action': 'uploaded', 'path': path}

    def _handle_file_deleted(self, event_data: Dict, webhook_event) -> Dict[str, Any]:
        """
        Handle file deleted event.
        
        Args:
            event_data: Event data
            webhook_event: WebhookEvent record
        
        Returns:
            Processing result
        """
        path = event_data.get('path', '')
        username = event_data.get('username', '')
        
        logger.info(f"File deleted: {path} by {username}")
        
        # Check if this is a processed outbound file
        if 'outbound' in path.lower() or path.startswith('/outbound/'):
            return self._handle_outbound_processed(event_data, webhook_event)
        
        return {'action': 'deleted', 'path': path}

    def _handle_inbound_file(self, event_data: Dict, webhook_event) -> Dict[str, Any]:
        """
        Handle new order file from Noon.
        
        Args:
            event_data: Event data
            webhook_event: WebhookEvent record
        
        Returns:
            Processing result
        """
        path = event_data.get('path', '')
        username = event_data.get('username', '')
        
        # Find associated user
        user = User.query.filter_by(sftp_username=username, is_active=True).first()
        if not user:
            return {'action': 'ignored', 'reason': 'User not found'}
        
        # Update sync log
        sync_log = SyncLog(
            batch_id=self._generate_batch_id(),
            user_id=user.id,
            sync_type='inbound',
            status='pending',
            direction='from_noon',
            file_path=path,
            file_name=path.split('/')[-1]
        )
        
        db.session.add(sync_log)
        db.session.commit()
        
        return {
            'action': 'inbound_detected',
            'batch_id': sync_log.batch_id,
            'path': path
        }

    def _handle_outbound_processed(self, event_data: Dict, webhook_event) -> Dict[str, Any]:
        """
        Handle outbound file processed by Noon (file deleted).
        
        Args:
            event_data: Event data
            webhook_event: WebhookEvent record
        
        Returns:
            Processing result
        """
        path = event_data.get('path', '')
        username = event_data.get('username', '')
        
        # Find the pending sync log
        sync_log = SyncLog.query.filter_by(
            user_id=webhook_event.user_id,
            sync_type='outbound',
            status='processing',
            file_path=path
        ).order_by(SyncLog.created_at.desc()).first()
        
        if sync_log:
            sync_log.status = 'completed'
            sync_log.completed_at = datetime.utcnow()
            db.session.commit()
            
            return {
                'action': 'outbound_completed',
                'batch_id': sync_log.batch_id
            }
        
        return {'action': 'ignored', 'reason': 'No pending sync found'}

    def _generate_batch_id(self) -> str:
        """Generate a unique batch ID."""
        import uuid
        return str(uuid.uuid4())


# Flask Blueprint for webhook endpoint
def create_webhook_blueprint(app):
    """
    Create Flask blueprint for webhook endpoints.
    
    Args:
        app: Flask application
    
    Returns:
        Blueprint with webhook routes
    """
    from flask import Blueprint, request, jsonify
    
    webhook_bp = Blueprint('webhooks', __name__)
    handler = WebhookHandler()
    
    @webhook_bp.route('/webhook/sftpgo', methods=['POST', 'GET'])
    def sftpgo_webhook():
        """
        SFTPGo webhook endpoint.
        
        GET: Health check
        POST: Receive webhook events
        """
        if request.method == 'GET':
            return jsonify({'status': 'ok', 'service': 'noon-sftp-webhook'})
        
        # Verify signature if configured
        signature = request.headers.get('X-SFTPGo-Signature', '')
        raw_payload = request.get_data(as_text=True)
        
        if config.WEBHOOK_SECRET and not handler.verify_signature(raw_payload, signature):
            logger.warning("Invalid webhook signature")
            return jsonify({'error': 'Invalid signature'}), 401
        
        # Get event type from header or body
        event_type = request.headers.get('X-SFTPGo-Event', request.json.get('event', ''))
        event_data = request.json.get('data', request.json)
        
        result = handler.process_event(event_type, event_data, raw_payload)
        
        if result['status'] == 'error':
            return jsonify(result), 500
        
        return jsonify(result)
    
    @webhook_bp.route('/webhook/status/<batch_id>', methods=['GET'])
    def get_batch_status(batch_id):
        """Get sync batch status."""
        sync_log = SyncLog.query.filter_by(batch_id=batch_id).first()
        if not sync_log:
            return jsonify({'error': 'Batch not found'}), 404
        return jsonify(sync_log.to_dict())
    
    return webhook_bp
