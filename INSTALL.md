# ☀️ Noon SFTP Connector SaaS - Installation Guide

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start](#quick-start)
3. [Production Setup](#production-setup)
4. [Google Sheets Add-on Setup](#google-sheets-add-on-setup)
5. [Noon Seller Lab Configuration](#noon-seller-lab-configuration)
6. [Testing](#testing)
7. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### System Requirements

- **OS**: Ubuntu 20.04/22.04 LTS (recommended), macOS, or Windows
- **Docker**: 20.10+ with Docker Compose
- **RAM**: Minimum 2GB (4GB recommended)
- **Storage**: Minimum 10GB free space

### Required Accounts

1. **Google Account** - For Google Sheets add-on
2. **Noon Seller Central** - For SFTP integration
3. **Domain** (production) - For SSL/TLS certificates

---

## Quick Start

### Step 1: Clone Repository

```bash
git clone <repository-url>
cd noon-sftp-saas
```

### Step 2: Start Development Environment

```bash
# Make scripts executable
chmod +x scripts/*.sh

# Start all services
./scripts/deploy.sh development
```

This starts:
- Backend API: http://localhost:5000
- SFTPGo Admin: http://localhost:8080
- PostgreSQL: localhost:5432

### Step 3: Configure SFTPGo

```bash
# Run SFTPGo setup script
./scripts/sftpgo-setup.sh
```

This configures:
- Admin API key
- Webhook endpoint
- System settings

### Step 4: Verify Services

```bash
# Check backend health
curl http://localhost:5000/health

# Check SFTPGo status
curl http://localhost:8080/api/v2/status
```

Expected responses:
- Backend: `{"status":"ok"}`
- SFTPGo: JSON with status information

---

## Production Setup

### Step 1: Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit configuration
nano .env
```

Required settings:

```env
# Security (generate with: python -c "import secrets; print(secrets.token_hex(32))")
SECRET_KEY=your-32-character-secret-key

# SFTPGo API Key (from SFTPGo admin panel)
SFTPGO_API_KEY=your-sftpgo-api-key

# Webhook secret (for security)
WEBHOOK_SECRET=your-webhook-secret

# Domain (for production)
DOMAIN=your-domain.com
```

### Step 2: Configure SSL/TLS

Option A: Let's Encrypt (Free)

```bash
# Install certbot
sudo apt install certbot

# Generate certificate
sudo certbot certonly --standalone -d your-domain.com

# Copy certificates
sudo cp /etc/letsencrypt/live/your-domain.com/fullchain.pem nginx/ssl/cert.pem
sudo cp /etc/letsencrypt/live/your-domain.com/privkey.pem nginx/ssl/key.pem
```

Option B: Custom Certificate

```bash
# Copy your certificate and key
cp your-cert.pem nginx/ssl/cert.pem
cp your-key.pem nginx/ssl/key.pem
```

### Step 3: Deploy Production

```bash
# Deploy with nginx reverse proxy
./scripts/deploy.sh production
```

Services:
- HTTPS: https://your-domain.com
- SFTP: your-domain.com:2022

### Step 4: Configure Firewall

```bash
# Allow required ports
sudo ufw allow 80
sudo ufw allow 443
sudo ufw allow 2022
sudo ufw enable
```

---

## Google Sheets Add-on Setup

### Step 1: Create Apps Script Project

1. Go to [Google Apps Script](https://script.google.com)
2. Click "New Project"
3. Name it "Noon SFTP Connector"

### Step 2: Copy Files

Create the following files in the script editor:

1. **Code.gs** - Copy content from `add-on/Code.gs`
2. **Sidebar.html** - Copy content from `add-on/Sidebar.html`
3. **Sidebar.js** - Copy content from `add-on/Sidebar.js`
4. **Sidebar.css** - Copy content from `add-on/Sidebar.css`

### Step 3: Save and Deploy

1. Click Save (💾 icon)
2. Go to Deploy > New deployment
3. Select "Add-on"
4. Click "Deploy"

### Step 4: Install in Spreadsheet

1. Create a new Google Sheet
2. Go to Extensions > Add-ons > Get add-ons
3. Search for "Noon SFTP Connector"
4. Click Install

---

## Noon Seller Lab Configuration

### Step 1: Access Seller Lab

1. Log into Noon Seller Central
2. Go to Seller Lab > Inventory
3. Click "SFTP Configuration"

### Step 2: Enter SFTP Credentials

From your Google Sheets add-on sidebar:

```
Host: your-domain.com (or server IP)
Port: 2022
Username: noon_xxxxxxxxxxxxx
Password: xxxxxxxxxxxxxxxx
Inbound Directory: /inbound
Outbound Directory: /outbound
```

### Step 3: Configure Sync

1. **Inventory Updates**:
   - Format: CSV
   - Frequency: Real-time (or scheduled)
   - Columns: partner_sku, stock_gross, price

2. **Order Downloads**:
   - Format: CSV
   - Frequency: Hourly (recommended)
   - Location: /inbound

### Step 4: Test Connection

1. In Seller Lab, click "Test Connection"
2. Should see "Connection successful"
3. Upload a test inventory file

---

## Testing

### 1. Test Backend API

```bash
# Health check
curl http://localhost:5000/health

# Provision test user
curl -X POST http://localhost:5000/api/users/provision \
  -H "Content-Type: application/json" \
  -d '{"sheet_id": "test123", "sheet_name": "Test Sheet", "region": "sa"}'
```

### 2. Test SFTP Connection

```bash
# Connect with sftp client
sftp -oPort=2022 noon_test123@localhost

# After connection, try:
ls -la /inbound
ls -la /outbound
```

### 3. Test Google Sheets Add-on

1. Open your Google Sheet
2. Extensions > Noon Connector > Open Dashboard
3. Click "Sync Now"
4. Check logs for success/error

### 4. Test Webhook (Optional)

```bash
# Send test webhook
curl -X POST http://localhost:5000/webhook/sftpgo \
  -H "Content-Type: application/json" \
  -d '{
    "event": "file.uploaded",
    "data": {
      "username": "noon_test123",
      "path": "/inbound/test.csv"
    }
  }'
```

---

## Troubleshooting

### Docker Issues

**Containers won't start**

```bash
# Check logs
docker-compose logs

# Restart services
docker-compose restart

# Check port conflicts
sudo netstat -tulpn | grep :5000
```

**Out of memory**

```bash
# Check memory usage
docker stats

# Increase Docker memory (Docker Desktop > Preferences)
```

### Backend Issues

**API returns 500**

```bash
# Check backend logs
docker-compose logs backend

# Common causes:
# - Database not connected
# - Invalid SFTPGo API key
# - Missing configuration
```

**Webhook not working**

```bash
# Verify webhook endpoint is accessible
curl http://your-domain.com/webhook/sftpgo

# Check SFTPGo webhook configuration
# In SFTPGo admin panel > Webhooks
```

### Google Sheets Issues

**Add-on won't load**

1. Check browser console for errors
2. Clear browser cache
3. Reinstall add-on

**Sync fails**

1. Check API URL is correct
2. Verify credentials were provisioned
3. Check Sheets has data to sync

### SFTPGo Issues

**Can't connect via SFTP**

1. Check firewall allows port 2022
2. Verify user was created
3. Check user is active (not deactivated)

**Files not appearing**

1. Check Noon is uploading to correct directory
2. Verify /inbound permissions
3. Check webhook logs

---

## Maintenance

### Database Backup

```bash
# Create backup
./scripts/deploy.sh backup

# Backups stored in: ./backups/
```

### Restore from Backup

```bash
./scripts/deploy.sh restore ./backups/backup_20240101_120000.sql
```

### Update Services

```bash
./scripts/deploy.sh update
```

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f backend
docker-compose logs -f sftpgo
```

### Reset Environment

```bash
# WARNING: Destroys all data!
./scripts/deploy.sh destroy
```

---

## Security Checklist

- [ ] Change default admin passwords
- [ ] Enable SSL/TLS in production
- [ ] Set strong SECRET_KEY
- [ ] Configure firewall rules
- [ ] Enable webhook signature verification
- [ ] Use environment variables for secrets
- [ ] Regular database backups
- [ ] Monitor access logs

---

## Support

- Create GitHub issue for bugs
- Check existing documentation
- Review troubleshooting section above
