#!/bin/bash
# Noon SFTP SaaS - SFTPGo Initial Setup Script
# This script configures SFTPGo for the Noon SFTP Gateway

set -e

# Configuration
SFTPGO_URL="${SFTPGO_URL:-http://localhost:8080}"
ADMIN_USER="${SFTPGO_ADMIN_USER:-admin}"
ADMIN_PASS="${SFTPGO_ADMIN_PASS:-admin}"
WEBHOOK_URL="${WEBHOOK_URL:-http://localhost:5000/webhook/sftpgo}"
WEBHOOK_SECRET="${WEBHOOK_SECRET:-}"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}[SETUP]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Wait for SFTPGo to be ready
wait_for_sftpgo() {
    log "Waiting for SFTPGo to be ready..."
    local max_attempts=30
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        if curl -s "$SFTPGO_URL/api/v2/status" > /dev/null 2>&1; then
            log "SFTPGo is ready!"
            return 0
        fi
        echo -n "."
        sleep 2
        attempt=$((attempt + 1))
    done
    
    error "SFTPGo did not become ready in time."
    exit 1
}

# Authenticate and get token
get_token() {
    log "Authenticating with SFTPGo..."
    
    local response=$(curl -s -X POST "$SFTPGO_URL/api/v2/token" \
        -H "Content-Type: application/json" \
        -d "{\"username\":\"$ADMIN_USER\",\"password\":\"$ADMIN_PASS\"}")
    
    local token=$(echo "$response" | grep -o '"token":"[^"]*"' | cut -d'"' -f4)
    
    if [ -z "$token" ]; then
        error "Failed to get authentication token"
        echo "Response: $response"
        exit 1
    fi
    
    echo "$token"
}

# Create admin API key
create_admin_key() {
    local token=$1
    
    log "Creating admin API key..."
    
    # Check if key already exists
    local existing=$(curl -s -X GET "$SFTPGO_URL/api/v2/apikeys" \
        -H "Authorization: Bearer $token")
    
    if echo "$existing" | grep -q "noon-backend"; then
        warn "Admin API key already exists. Skipping creation."
        return 0
    fi
    
    local response=$(curl -s -X POST "$SFTPGO_URL/api/v2/apikeys" \
        -H "Authorization: Bearer $token" \
        -H "Content-Type: application/json" \
        -d '{
            "name": "noon-backend",
            "scopes": ["*"],
            "expires_at": "2099-12-31T23:59:59Z"
        }')
    
    local key=$(echo "$response" | grep -o '"key":"[^"]*"' | cut -d'"' -f4)
    
    if [ -z "$key" ]; then
        warn "Failed to create API key"
        echo "Response: $response"
        return 1
    fi
    
    log "Admin API key created successfully!"
    echo ""
    echo "============================================"
    echo "IMPORTANT: Save this API key securely!"
    echo "============================================"
    echo "API Key: $key"
    echo "============================================"
    echo ""
    
    # Save to .env file
    if [ -f "../.env" ]; then
        sed -i "s/SFTPGO_API_KEY=.*/SFTPGO_API_KEY=$key/" ../.env
        log "API key saved to .env file"
    fi
}

# Configure webhook
configure_webhook() {
    local token=$1
    
    log "Configuring webhook..."
    
    # Delete existing webhook if exists
    local webhooks=$(curl -s -X GET "$SFTPGO_URL/api/v2/webhooks" \
        -H "Authorization: Bearer $token")
    
    local webhook_id=$(echo "$webhooks" | grep -o '"id":[0-9]*' | head -1 | cut -d':' -f2)
    
    if [ -n "$webhook_id" ]; then
        log "Deleting existing webhook..."
        curl -s -X DELETE "$SFTPGO_URL/api/v2/webhooks/$webhook_id" \
            -H "Authorization: Bearer $token"
    fi
    
    # Create new webhook
    local webhook_data='{
        "name": "noon-backend-webhook",
        "endpoint": "'"$WEBHOOK_URL"'",
        "events": [
            "file.uploaded",
            "file.deleted"
        ],
        "skip_tls_verify": false,
        "active": true'
    
    if [ -n "$WEBHOOK_SECRET" ]; then
        webhook_data="$webhook_data, \"secret\": \"$WEBHOOK_SECRET\""
    fi
    
    webhook_data="$webhook_data}"
    
    local response=$(curl -s -X POST "$SFTPGO_URL/api/v2/webhooks" \
        -H "Authorization: Bearer $token" \
        -H "Content-Type: application/json" \
        -d "$webhook_data")
    
    local new_webhook_id=$(echo "$response" | grep -o '"id":[0-9]*' | head -1 | cut -d':' -f2)
    
    if [ -n "$new_webhook_id" ]; then
        log "Webhook configured successfully (ID: $new_webhook_id)"
    else
        warn "Failed to configure webhook"
        echo "Response: $response"
    fi
}

# Configure system settings
configure_system() {
    local token=$1
    
    log "Configuring system settings..."
    
    # Enable REST API (it should be enabled by default)
    # Set session expiry
    curl -s -X PUT "$SFTPGO_URL/api/v2/config" \
        -H "Authorization: Bearer $token" \
        -H "Content-Type: application/json" \
        -d '{
            "common": {
                "idle_session_timeout": 3600,
                "max_session_duration": 43200
            },
            "httpd": {
                "enable_web_admin": true,
                "enable_rest_api": true
            }
        }'
    
    log "System settings updated."
}

# Show connection info
show_connection_info() {
    local ip=$(hostname -I 2>/dev/null | awk '{print $1}' || echo "localhost")
    
    echo ""
    echo "============================================"
    echo "         SETUP COMPLETE!"
    echo "============================================"
    echo ""
    echo "SFTPGo Admin Panel:"
    echo "  URL: http://$ip:8080"
    echo "  User: $ADMIN_USER"
    echo "  Password: $ADMIN_PASS"
    echo ""
    echo "Webhook Endpoint:"
    echo "  URL: $WEBHOOK_URL"
    echo ""
    echo "Backend API:"
    echo "  URL: http://$ip:5000"
    echo ""
    echo "SFTP Connection:"
    echo "  Host: $ip"
    echo "  Port: 2022"
    echo ""
    echo "============================================"
}

# Main
main() {
    log "Starting SFTPGo setup..."
    
    wait_for_sftpgo
    
    local token=$(get_token)
    
    create_admin_key "$token"
    configure_webhook "$token"
    configure_system "$token"
    
    show_connection_info
    
    log "SFTPGo setup complete!"
}

main "$@"
