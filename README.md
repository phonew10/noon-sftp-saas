# ☀️ Noon SFTP Connector SaaS

A zero-infrastructure SFTP solution for noon.com sellers. This SaaS provides a managed SFTP gateway that automatically syncs inventory and orders between Google Sheets and Noon.

## 🌟 Features

- **Managed SFTP Endpoint** - No need to maintain your own SFTP server
- **Google Sheets Integration** - Sync directly from your spreadsheet
- **Automatic Sync** - Hourly auto-sync with manual trigger
- **Noon CSV Processing** - Validates and formats data for Noon
- **Real-time Status** - Track sync status and processing
- **Multi-region Support** - UAE, Saudi, Egypt, Kuwait, Bahrain, Qatar

## 📁 Project Structure

```
noon-sftp-saas/
├── backend/                 # Python Flask API
│   ├── app.py              # Main application
│   ├── config.py           # Configuration
│   ├── models.py           # Database models
│   ├── sftpgo_client.py    # SFTPGo API client
│   ├── webhook_handler.py  # Webhook processing
│   ├── noon_processor.py   # Noon CSV processor
│   ├── requirements.txt
│   └── Dockerfile
├── add-on/                 # Google Apps Script
│   ├── Code.gs             # Main logic
│   ├── Sidebar.html        # UI
│   ├── Sidebar.js          # Frontend
│   └── Sidebar.css         # Styles
├── scripts/
│   ├── deploy.sh           # Deployment script
│   └── sftpgo-setup.sh     # SFTPGo configuration
├── nginx/
│   └── nginx.conf          # Reverse proxy config
├── docker-compose.yml      # Docker services
├── README.md
└── INSTALL.md
```

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Google Account (for Sheets add-on)
- Noon Seller Central account

### Development Setup

```bash
# 1. Clone and enter directory
cd noon-sftp-saas

# 2. Start services
./scripts/deploy.sh development

# 3. Configure SFTPGo
./scripts/sftpgo-setup.sh

# 4. Create .env file with your settings
# Edit backend/instance/config.py

# 5. Access services
# - Backend API: http://localhost:5000
# - SFTPGo Admin: http://localhost:8080
```

### Production Setup

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env with your settings

# 2. Deploy
./scripts/deploy.sh production

# 3. Configure SSL/TLS
# Add certificates to nginx/ssl/

# 4. Set up webhook
# Configure your domain's DNS and firewall
```

## 📖 Usage

### 1. Install Google Sheets Add-on

1. Open your Google Sheet
2. Extensions > Apps Script
3. Copy files from `add-on/` folder
4. Save and run `onOpen()`
5. Refresh the sheet

### 2. Configure Connection

1. Open Noon Connector from the menu
2. Enter your API URL and region
3. Click "Configure"
4. Copy SFTP credentials to Noon Seller Lab

### 3. Sync Data

- **Fetch Orders**: Click "Fetch Orders from Noon"
- **Export Inventory**: Click "Export to Noon"
- **Auto-sync**: Runs every hour automatically

## 🔧 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/users/provision` | Create SFTP user |
| GET | `/api/users/{id}/credentials` | Get SFTP credentials |
| POST | `/api/sync/outbound` | Export to Noon |
| POST | `/api/sync/inbound` | Fetch orders |
| GET | `/api/sync/status/{batch_id}` | Check sync status |
| POST | `/webhook/sftpgo` | SFTPGo webhook |

## ⚙️ Configuration

### Environment Variables

```env
# Flask
SECRET_KEY=your-secret-key
DEBUG=False

# Database
DATABASE_URI=postgresql://user:pass@localhost:5432/db

# SFTPGo
SFTPGO_BASE_URL=http://localhost:8080/api/v2
SFTPGO_API_KEY=your-api-key

# Webhook
WEBHOOK_SECRET=your-webhook-secret
```

### Noon Regions

| Code | Region | SFTP Host |
|------|--------|-----------|
| sa | Saudi Arabia | sftp.noon.sa |
| ae | UAE | sftp.noon.ae |
| eg | Egypt | sftp.noon.eg |
| kw | Kuwait | sftp.noon.kw |
| bh | Bahrain | sftp.noon.bh |
| qa | Qatar | sftp.noon.qa |

## 📊 CSV Format

### Required Columns for Export

```csv
partner_sku,stock_gross,price
SKU001,100,99.99
SKU002,50,149.99
```

### Optional Columns

- `sku`, `barcode`, `name`, `brand`
- `price_discounted`, `price_compare_at`
- `quantity`, `status`

## 🔒 Security

- SFTP passwords encrypted at rest
- OAuth2 for Google authentication
- Webhook signature verification
- Rate limiting on all endpoints
- CORS protection

## 📈 Monitoring

- Health check: `GET /health`
- Detailed status: `GET /health/detailed`
- Logs: `docker-compose logs -f`

## 🛠️ Troubleshooting

### Common Issues

1. **SFTP Connection Failed**
   - Check firewall allows port 2022
   - Verify credentials in add-on

2. **Sync Not Working**
   - Check webhook is configured
   - Verify SFTPGo admin API key

3. **CSV Validation Errors**
   - Ensure required columns exist
   - Check data types are correct

### View Logs

```bash
# Backend logs
docker-compose logs backend

# SFTPGo logs
docker-compose logs sftpgo
```

## 📝 License

MIT License - see LICENSE file

## 🤝 Contributing

1. Fork the repository
2. Create feature branch
3. Make changes
4. Submit pull request

## 📞 Support

- Create an issue on GitHub
- Check documentation in INSTALL.md
