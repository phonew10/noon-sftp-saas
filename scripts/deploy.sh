#!/bin/bash
# Noon SFTP SaaS - Production Deployment Script
# Usage: ./deploy.sh [production|development]

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="noon-sftp-saas"
COMPOSE_FILE="docker-compose.yml"
ENV_FILE=".env"

# Functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed. Please install Docker first."
        exit 1
    fi
    
    # Check Docker Compose
    if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
        log_error "Docker Compose is not installed. Please install Docker Compose first."
        exit 1
    fi
    
    log_info "All prerequisites met."
}

# Load environment variables
load_env() {
    if [ -f "$ENV_FILE" ]; then
        log_info "Loading environment from $ENV_FILE"
        set -a
        source "$ENV_FILE"
        set +a
    else
        log_warn "No $ENV_FILE found. Creating template..."
        cat > "$ENV_FILE" << 'EOF'
# Noon SFTP SaaS Environment Configuration
# Copy this file and customize for your environment

# Flask Secret Key (generate with: python -c "import secrets; print(secrets.token_hex(32))")
SECRET_KEY=change-this-to-secure-random-key

# SFTPGo API Key (generate in SFTPGo admin panel)
SFTPGO_API_KEY=your-sftpgo-api-key

# SFTPGo Admin Password
SFTPGO_ADMIN_PASSWORD=change-this-password

# Webhook Secret (for secure webhook callbacks)
WEBHOOK_SECRET=your-webhook-secret

# Domain for production (if using nginx)
DOMAIN=your-domain.com

# SSL Certificate path (for production)
SSL_CERT_PATH=./nginx/ssl/cert.pem
SSL_KEY_PATH=./nginx/ssl/key.pem
EOF
        log_warn "Please customize $ENV_FILE before running production deployment."
    fi
}

# Build and start services
deploy() {
    local env=${1:-development}
    
    log_info "Deploying in $env mode..."
    
    if [ "$env" = "production" ]; then
        # Build images
        log_info "Building Docker images..."
        docker-compose -f "$COMPOSE_FILE" build
        
        # Start services
        log_info "Starting services..."
        docker-compose -f "$COMPOSE_FILE" up -d
        
        # Wait for services to be healthy
        log_info "Waiting for services to be healthy..."
        sleep 10
        
        # Check health
        check_health
        
    else
        # Development mode - run in background
        log_info "Starting services in development mode..."
        docker-compose -f "$COMPOSE_FILE" up -d
        
        log_info "Development services started."
        log_info "Backend API: http://localhost:5000"
        log_info "SFTPGo Admin: http://localhost:8080"
    fi
    
    log_info "Deployment complete!"
}

# Check service health
check_health() {
    log_info "Checking service health..."
    
    # Check backend
    local backend_status=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:5000/health || echo "000")
    if [ "$backend_status" = "200" ]; then
        log_info "Backend API: HEALTHY"
    else
        log_warn "Backend API: UNHEALTHY (status: $backend_status)"
    fi
    
    # Check SFTPGo
    local sftpgo_status=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/api/v2/status || echo "000")
    if [ "$sftpgo_status" = "200" ]; then
        log_info "SFTPGo: HEALTHY"
    else
        log_warn "SFTPGo: UNHEALTHY (status: $sftpgo_status)"
    fi
}

# Stop services
stop() {
    log_info "Stopping services..."
    docker-compose -f "$COMPOSE_FILE" down
    log_info "Services stopped."
}

# Stop and remove data
destroy() {
    log_warn "This will remove all data and containers!"
    read -p "Are you sure? [y/N] " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        log_info "Destroying all services and data..."
        docker-compose -f "$COMPOSE_FILE" down -v
        log_info "All services and data destroyed."
    else
        log_info "Aborted."
    fi
}

# View logs
logs() {
    local service=${1:-}
    
    if [ -n "$service" ]; then
        docker-compose -f "$COMPOSE_FILE" logs -f "$service"
    else
        docker-compose -f "$COMPOSE_FILE" logs -f
    fi
}

# Show status
status() {
    log_info "Service Status:"
    docker-compose -f "$COMPOSE_FILE" ps
}

# Backup database
backup_db() {
    local backup_dir="./backups"
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="$backup_dir/backup_$timestamp.sql"
    
    mkdir -p "$backup_dir"
    
    log_info "Creating database backup: $backup_file"
    
    docker exec noon-postgres pg_dump -U postgres -d sftpgo > "$backup_file"
    
    log_info "Backup created: $backup_file"
    log_info "Backup size: $(du -h "$backup_file" | cut -f1)"
}

# Restore database
restore_db() {
    local backup_file=$1
    
    if [ -z "$backup_file" ]; then
        log_error "Please specify a backup file to restore."
        exit 1
    fi
    
    if [ ! -f "$backup_file" ]; then
        log_error "Backup file not found: $backup_file"
        exit 1
    fi
    
    log_warn "This will replace the current database!"
    read -p "Continue? [y/N] " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        log_info "Restoring database from: $backup_file"
        cat "$backup_file" | docker exec -i noon-postgres psql -U postgres -d sftpgo
        log_info "Database restored."
    fi
}

# Update services
update() {
    log_info "Pulling latest images..."
    docker-compose -f "$COMPOSE_FILE" pull
    
    log_info "Rebuilding and restarting..."
    docker-compose -f "$COMPOSE_FILE" up -d --build
    
    log_info "Update complete."
}

# Show help
show_help() {
    echo "Noon SFTP SaaS - Deployment Script"
    echo ""
    echo "Usage: $0 [command] [options]"
    echo ""
    echo "Commands:"
    echo "  deploy [env]      Deploy services (default: development)"
    echo "  stop              Stop all services"
    echo "  destroy           Stop and remove all data"
    echo "  logs [service]    View logs (all services or specific)"
    echo "  status            Show service status"
    echo "  health            Check service health"
    echo "  backup            Create database backup"
    echo "  restore <file>    Restore database from backup"
    echo "  update            Update to latest version"
    echo "  help              Show this help message"
    echo ""
    echo "Environments:"
    echo "  development       Run in development mode"
    echo "  production        Run in production mode"
}

# Main entry point
main() {
    cd "$(dirname "$0")"
    
    check_prerequisites
    load_env
    
    local command=${1:-deploy}
    local env=${2:-development}
    
    case "$command" in
        deploy)
            deploy "$env"
            ;;
        stop)
            stop
            ;;
        destroy)
            destroy
            ;;
        logs)
            logs "$2"
            ;;
        status)
            status
            ;;
        health)
            check_health
            ;;
        backup)
            backup_db
            ;;
        restore)
            restore_db "$2"
            ;;
        update)
            update
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            log_error "Unknown command: $command"
            show_help
            exit 1
            ;;
    esac
}

main "$@"
