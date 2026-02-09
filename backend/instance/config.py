# Instance configuration (gitignored)
# Copy this file from config.py.example and customize

# Flask
SECRET_KEY = 'change-this-to-a-secure-random-key'
DEBUG = False
TESTING = False

# Database
# SQLite (development)
# DATABASE_URI = 'sqlite:///noon_sftp.db'

# PostgreSQL (production)
DATABASE_URI = 'postgresql://user:password@localhost:5432/noon_sftp'

# SFTPGo
SFTPGO_BASE_URL = 'http://localhost:8080/api/v2'
SFTPGO_API_KEY = 'your-sftpgo-api-key'
SFTPGO_ADMIN_USER = 'admin'
SFTPGO_ADMIN_PASSWORD = 'change-this-password'

# Webhook
WEBHOOK_SECRET = 'your-webhook-secret-key'
WEBHOOK_ENABLED = True

# Logging
LOG_LEVEL = 'INFO'
