"""
Database models for Noon SFTP Connector SaaS.
Uses SQLAlchemy ORM with SQLite backend (swappable to PostgreSQL).
"""

import uuid
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model):
    """
    User model representing a Google Sheet user.
    Each user has an associated SFTPGo account.
    """
    __tablename__ = 'users'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    sheet_id = db.Column(db.String(255), unique=True, nullable=False, index=True)
    sheet_name = db.Column(db.String(255), nullable=True)
    sftp_username = db.Column(db.String(255), unique=True, nullable=False, index=True)
    sftp_password_hash = db.Column(db.String(255), nullable=False)
    sftp_password_plain = db.Column(db.String(255), nullable=True)  # Store encrypted in production
    region = db.Column(db.String(10), nullable=False, default='sa')
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_sync_at = db.Column(db.DateTime, nullable=True)

    # Relationship to sync logs
    sync_logs = db.relationship('SyncLog', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password):
        """Set the SFTP password (hashed)."""
        self.sftp_password_hash = generate_password_hash(password)
        self.sftp_password_plain = password

    def check_password(self, password):
        """Check the SFTP password."""
        return check_password_hash(self.sftp_password_hash, password)

    def get_password_plain(self):
        """Get the plain password (use with caution)."""
        return self.sftp_password_plain

    def to_dict(self, include_credentials=False):
        """
        Convert user to dictionary.
        
        Args:
            include_credentials: Whether to include plain password in response
        
        Returns:
            Dictionary representation of user
        """
        data = {
            'id': self.id,
            'sheet_id': self.sheet_id,
            'sheet_name': self.sheet_name,
            'sftp_username': self.sftp_username,
            'region': self.region,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'last_sync_at': self.last_sync_at.isoformat() if self.last_sync_at else None
        }
        
        if include_credentials:
            data['sftp_password'] = self.get_password_plain()
        
        return data

    def __repr__(self):
        return f'<User {self.sftp_username}>'


class SyncLog(db.Model):
    """
    Sync log model for tracking sync operations.
    """
    __tablename__ = 'sync_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id = db.Column(db.String(36), unique=True, nullable=False, index=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    sync_type = db.Column(db.String(20), nullable=False)  # 'outbound' or 'inbound'
    status = db.Column(db.String(20), nullable=False, default='pending')  # 'pending', 'processing', 'completed', 'failed'
    direction = db.Column(db.String(20), nullable=False)  # 'to_noon' or 'from_noon'
    file_name = db.Column(db.String(255), nullable=True)
    file_path = db.Column(db.String(512), nullable=True)
    record_count = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        """Convert sync log to dictionary."""
        return {
            'batch_id': self.batch_id,
            'sync_type': self.sync_type,
            'status': self.status,
            'direction': self.direction,
            'file_name': self.file_name,
            'record_count': self.record_count,
            'error_message': self.error_message,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }

    def __repr__(self):
        return f'<SyncLog {self.batch_id} - {self.status}>'


class WebhookEvent(db.Model):
    """
    Webhook event model for storing SFTPGo webhook events.
    """
    __tablename__ = 'webhook_events'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_type = db.Column(db.String(100), nullable=False, index=True)
    event_data = db.Column(db.JSON, nullable=False)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True, index=True)
    processed = db.Column(db.Boolean, default=False, nullable=False)
    processed_at = db.Column(db.DateTime, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        """Convert webhook event to dictionary."""
        return {
            'id': self.id,
            'event_type': self.event_type,
            'event_data':            'user_id': self.user_id self.event_data,
,
            'processed': self.processed,
            'processed_at': self.processed_at.isoformat() if self.processed_at else None,
            'error_message': self.error_message,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

    def __repr__(self):
        return f'<WebhookEvent {self.event_type}>'


def init_db(app):
    """
    Initialize the database with the Flask app.
    
    Args:
        app: Flask application instance
    """
    db.init_app(app)
    
    with app.app_context():
        db.create_all()
