"""
Configuration module for Noon SFTP Connector SaaS.
Loads configuration from environment variables and instance/config.py.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = Path(__file__).parent.parent / '.env'
if env_path.exists():
    load_dotenv(env_path)


class Config:
    """Base configuration class."""

    # Flask Configuration
    SECRET_KEY = os.environ.get('SECRET_KEY', os.urandom(32).hex())
    DEBUG = os.environ.get('DEBUG', 'False').lower() == 'true'
    TESTING = os.environ.get('TESTING', 'False').lower() == 'true'

    # Application Configuration
    APP_NAME = 'Noon SFTP Connector SaaS'
    API_VERSION = 'v1'

    # Database Configuration
    # Use SQLite for development, PostgreSQL for production
    DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')
    
    if DB_TYPE == 'sqlite':
        BASE_DIR = Path(__file__).parent.parent
        DATABASE_URI = os.environ.get(
            'DATABASE_URI',
            f'sqlite:///{BASE_DIR / "instance" / "noon_sftp.db"}'
        )
    else:
        DATABASE_URI = os.environ.get(
            'DATABASE_URI',
            'postgresql://user:password@localhost:5432/noon_sftp'
        )

    # SFTPGo Configuration
    SFTPGO_BASE_URL = os.environ.get('SFTPGO_BASE_URL', 'http://localhost:8080/api/v2')
    SFTPGO_API_KEY = os.environ.get('SFTPGO_API_KEY', '')
    SFTPGO_ADMIN_USER = os.environ.get('SFTPGO_ADMIN_USER', 'admin')
    SFTPGO_ADMIN_PASSWORD = os.environ.get('SFTPGO_ADMIN_PASSWORD', 'admin')

    # SFTP Configuration
    SFTP_VIRTUAL_ROOT = os.environ.get('SFTP_VIRTUAL_ROOT', '/var/lib/sftpgo/data')
    SFTP_USER_PREFIX = os.environ.get('SFTP_USER_PREFIX', 'noon_')

    # Noon CSV Configuration
    NOON_REQUIRED_COLUMNS = [
        'partner_sku',
        'stock_gross',
        'price'
    ]
    NOON_CSV_DELIMITER = os.environ.get('NOON_CSV_DELIMITER', ',')
    NOON_ENCODING = os.environ.get('NOON_ENCODING', 'utf-8')

    # Region Configuration
    NOON_REGIONS = {
        'sa': {
            'name': 'Saudi Arabia',
            'endpoint': 'https://api.noon.com',
            'sftp_host': 'sftp.noon.sa'
        },
        'ae': {
            'name': 'UAE',
            'endpoint': 'https://api.noon.com',
            'sftp_host': 'sftp.noon.ae'
        },
        'eg': {
            'name': 'Egypt',
            'endpoint': 'https://api.noon.com',
            'sftp_host': 'sftp.noon.eg'
        },
        'kw': {
            'name': 'Kuwait',
            'endpoint': 'https://api.noon.com',
            'sftp_host': 'sftp.noon.kw'
        },
        'bh': {
            'name': 'Bahrain',
            'endpoint': 'https://api.noon.com',
            'sftp_host': 'sftp.noon.bh'
        },
        'qa': {
            'name': 'Qatar',
            'endpoint': 'https://api.noon.com',
            'sftp_host': 'sftp.noon.qa'
        }
    }

    # Webhook Configuration
    WEBHOOK_SECRET = os.environ.get('WEBHOOK_SECRET', '')
    WEBHOOK_ENABLED = os.environ.get('WEBHOOK_ENABLED', 'True').lower() == 'true'

    # Logging Configuration
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
    LOG_FORMAT = os.environ.get(
        'LOG_FORMAT',
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # CORS Configuration
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '*').split(',')

    # Rate Limiting
    RATELIMIT_DEFAULT = os.environ.get('RATELIMIT_DEFAULT', '200 per day')

    # Session Configuration
    SESSION_TIMEOUT = int(os.environ.get('SESSION_TIMEOUT', 3600))


class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False
    TESTING = False
    DB_TYPE = 'postgresql'
    LOG_LEVEL = 'WARNING'
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '').split(',')


class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True
    TESTING = True
    LOG_LEVEL = 'DEBUG'


class TestingConfig(Config):
    """Testing configuration."""
    DEBUG = True
    TESTING = True
    DATABASE_URI = 'sqlite:///:memory:'
    LOG_LEVEL = 'DEBUG'


# Configuration mapping
config_map = {
    'production': ProductionConfig,
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}


def get_config(env=None):
    """
    Get configuration based on environment.
    
    Args:
        env: Environment name ('production', 'development', 'testing')
    
    Returns:
        Configuration class instance
    """
    if env is None:
        env = os.environ.get('FLASK_ENV', 'development')
    
    config_class = config_map.get(env, config_map['default'])
    return config_class()


# Global config instance
config = get_config()
