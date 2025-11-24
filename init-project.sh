#!/bin/bash
# Wacon Scraping Project Initialization Script
# Sets up the complete production-ready environment

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_NAME="wacon_scraping"
ENVIRONMENT="${ENVIRONMENT:-production}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m' # No Color

# Logging functions
log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $*"
}

log_success() {
    echo -e "${GREEN}[$(date '+%Y-%m-%d %H:%M:%S')] ✓${NC} $*"
}

log_warning() {
    echo -e "${YELLOW}[$(date '+%Y-%m-%d %H:%M:%S')] ⚠${NC} $*"
}

log_error() {
    echo -e "${RED}[$(date '+%Y-%m-%d %H:%M:%S')] ✗${NC} $*" >&2
}

log_header() {
    echo
    echo -e "${BOLD}$*${NC}"
    echo "$(printf '=%.0s' $(seq 1 ${#1}))"
}

# Check system requirements
check_requirements() {
    log_header "Checking System Requirements"
    
    local missing_tools=()
    local tools=("docker" "docker-compose" "git" "curl" "openssl")
    
    for tool in "${tools[@]}"; do
        if command -v "${tool}" >/dev/null 2>&1; then
            log_success "${tool} is installed"
        else
            log_error "${tool} is not installed"
            missing_tools+=("${tool}")
        fi
    done
    
    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        log_error "Missing required tools: ${missing_tools[*]}"
        log "Please install the missing tools and run this script again"
        exit 1
    fi
    
    # Check Docker daemon
    if docker info >/dev/null 2>&1; then
        log_success "Docker daemon is running"
    else
        log_error "Docker daemon is not running"
        log "Please start Docker and run this script again"
        exit 1
    fi
}

# Create project structure
create_project_structure() {
    log_header "Creating Project Structure"
    
    local dirs=(
        "logs"
        "backups"
        "backups/database"
        "backups/media"
        "backups/configs"
        "nginx/ssl"
        "redis"
        "staticfiles"
    )
    
    for dir in "${dirs[@]}"; do
        if [[ ! -d "${SCRIPT_DIR}/${dir}" ]]; then
            mkdir -p "${SCRIPT_DIR}/${dir}"
            log_success "Created directory: ${dir}"
        else
            log "Directory already exists: ${dir}"
        fi
    done
}

# Setup environment variables
setup_environment() {
    log_header "Setting Up Environment Variables"
    
    local env_file="${SCRIPT_DIR}/.env"
    local env_template="${SCRIPT_DIR}/.env.production"
    
    if [[ ! -f "${env_file}" ]]; then
        if [[ -f "${env_template}" ]]; then
            cp "${env_template}" "${env_file}"
            log_success "Created .env file from template"
            log_warning "Please edit .env file and set your actual values"
        else
            log_error ".env.production template not found"
            return 1
        fi
    else
        log "Environment file already exists"
    fi
    
    # Validate required variables
    local required_vars=("SECRET_KEY" "POSTGRES_PASSWORD" "ALLOWED_HOSTS")
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if ! grep -q "^${var}=" "${env_file}" || grep -q "^${var}=.*your_.*" "${env_file}"; then
            missing_vars+=("${var}")
        fi
    done
    
    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_warning "Please set these variables in .env file: ${missing_vars[*]}"
    fi
}

# Generate SSL certificates
setup_ssl() {
    log_header "Setting Up SSL Certificates"
    
    if [[ -f "${SCRIPT_DIR}/generate-ssl.sh" ]]; then
        chmod +x "${SCRIPT_DIR}/generate-ssl.sh"
        
        if [[ "${ENVIRONMENT}" == "production" ]]; then
            log "Run './generate-ssl.sh letsencrypt -d your-domain.com -e your-email@domain.com' for production SSL"
        else
            log "Generating development SSL certificate..."
            "${SCRIPT_DIR}/generate-ssl.sh" self-signed
            log_success "Development SSL certificate generated"
        fi
    else
        log_warning "SSL generation script not found"
    fi
}

# Build Docker images
build_images() {
    log_header "Building Docker Images"
    
    local compose_files=("-f" "docker-compose.yml")
    
    if [[ "${ENVIRONMENT}" == "production" ]]; then
        compose_files+=("-f" "docker-compose.prod.yml")
    fi
    
    log "Building Docker images..."
    if docker-compose "${compose_files[@]}" build --no-cache; then
        log_success "Docker images built successfully"
    else
        log_error "Failed to build Docker images"
        return 1
    fi
}

# Initialize database
init_database() {
    log_header "Initializing Database"
    
    local compose_files=("-f" "docker-compose.yml")
    
    if [[ "${ENVIRONMENT}" == "production" ]]; then
        compose_files+=("-f" "docker-compose.prod.yml")
    fi
    
    # Start database service
    log "Starting database service..."
    docker-compose "${compose_files[@]}" up -d db redis
    
    # Wait for database to be ready
    log "Waiting for database to be ready..."
    local retries=30
    while [[ ${retries} -gt 0 ]]; do
        if docker-compose "${compose_files[@]}" exec -T db pg_isready -U postgres >/dev/null 2>&1; then
            log_success "Database is ready"
            break
        fi
        retries=$((retries - 1))
        sleep 2
    done
    
    if [[ ${retries} -eq 0 ]]; then
        log_error "Database failed to start"
        return 1
    fi
    
    # Run migrations
    log "Running database migrations..."
    if docker-compose "${compose_files[@]}" run --rm django python manage.py migrate; then
        log_success "Database migrations completed"
    else
        log_error "Database migrations failed"
        return 1
    fi
    
    # Create superuser
    log "Creating superuser..."
    docker-compose "${compose_files[@]}" run --rm django python manage.py shell << 'EOF'
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print("Superuser created: admin/admin123")
else:
    print("Superuser already exists")
EOF
}

# Setup monitoring
setup_monitoring() {
    log_header "Setting Up Monitoring and Health Checks"
    
    # Make scripts executable
    local scripts=("monitor.sh" "backup.sh" "health_checks.py" "deploy.sh")
    
    for script in "${scripts[@]}"; do
        if [[ -f "${SCRIPT_DIR}/${script}" ]]; then
            chmod +x "${SCRIPT_DIR}/${script}"
            log_success "Made ${script} executable"
        fi
    done
    
    # Test health checks
    log "Testing health check system..."
    if python3 "${SCRIPT_DIR}/health_checks.py" --json >/dev/null 2>&1; then
        log_success "Health check system is working"
    else
        log_warning "Health check system needs configuration"
    fi
}

# Setup cron jobs
setup_cron() {
    log_header "Setting Up Cron Jobs"
    
    log "Recommended cron jobs:"
    echo "# Backup database daily at 2 AM"
    echo "0 2 * * * ${SCRIPT_DIR}/backup.sh --db-only >/dev/null 2>&1"
    echo
    echo "# Full backup weekly on Sunday at 3 AM"
    echo "0 3 * * 0 ${SCRIPT_DIR}/backup.sh >/dev/null 2>&1"
    echo
    echo "# Monitor system every 5 minutes"
    echo "*/5 * * * * ${SCRIPT_DIR}/monitor.sh --quiet >/dev/null 2>&1"
    echo
    echo "# Check SSL certificate renewal monthly"
    echo "0 3 1 * * ${SCRIPT_DIR}/generate-ssl.sh renew >/dev/null 2>&1"
    echo
    log "Add these to your crontab with: crontab -e"
}

# Start services
start_services() {
    log_header "Starting Services"
    
    local compose_files=("-f" "docker-compose.yml")
    
    if [[ "${ENVIRONMENT}" == "production" ]]; then
        compose_files+=("-f" "docker-compose.prod.yml")
    fi
    
    log "Starting all services..."
    if docker-compose "${compose_files[@]}" up -d; then
        log_success "All services started successfully"
        
        # Wait for services to be ready
        sleep 10
        
        # Show service status
        log "Service status:"
        docker-compose "${compose_files[@]}" ps
        
        # Test connectivity
        log "Testing service connectivity..."
        if curl -s http://localhost:8000/admin/ >/dev/null; then
            log_success "Django admin is accessible at http://localhost:8000/admin/"
        else
            log_warning "Django admin not yet accessible (may need more time to start)"
        fi
        
    else
        log_error "Failed to start services"
        return 1
    fi
}

# Show final status and information
show_final_status() {
    log_header "Setup Complete!"
    
    echo
    echo -e "${GREEN}🎉 Wacon Scraping has been successfully initialized!${NC}"
    echo
    echo -e "${BOLD}Next Steps:${NC}"
    echo "1. Edit .env file with your actual configuration values"
    echo "2. Configure your domain and SSL certificates for production"
    echo "3. Set up monitoring and alerting (Telegram, Slack, email)"
    echo "4. Add recommended cron jobs for automated backups and monitoring"
    echo
    echo -e "${BOLD}URLs:${NC}"
    echo "• Django Admin: http://localhost:8000/admin/ (admin/admin123)"
    echo "• Health Check: http://localhost:8000/health/"
    echo "• Main App: http://localhost:8000/"
    echo
    echo -e "${BOLD}Useful Commands:${NC}"
    echo "• Start services: docker-compose up -d"
    echo "• Stop services: docker-compose down"
    echo "• View logs: docker-compose logs -f"
    echo "• Backup database: ./backup.sh --db-only"
    echo "• Monitor system: ./monitor.sh"
    echo "• Health check: python3 health_checks.py"
    echo
    echo -e "${BOLD}Important Files:${NC}"
    echo "• Configuration: .env"
    echo "• Logs: logs/"
    echo "• Backups: backups/"
    echo "• SSL certificates: nginx/ssl/"
    echo
    if [[ "${ENVIRONMENT}" == "production" ]]; then
        echo -e "${YELLOW}⚠ Production Environment Checklist:${NC}"
        echo "□ Set strong passwords in .env file"
        echo "□ Configure proper domain and SSL certificates"
        echo "□ Set up monitoring and alerting"
        echo "□ Configure firewall and security settings"
        echo "□ Set up regular backups"
        echo "□ Test disaster recovery procedures"
    fi
}

# Error handler
cleanup_on_error() {
    log_error "Setup failed. Cleaning up..."
    docker-compose down >/dev/null 2>&1 || true
    exit 1
}

# Show usage
show_usage() {
    cat << EOF
Usage: $0 [OPTIONS]

Initialize Wacon Scraping project with complete production-ready setup.

OPTIONS:
    -h, --help          Show this help message
    -e, --env           Environment: development|production (default: production)
    --skip-build        Skip Docker image building
    --skip-db           Skip database initialization
    --skip-ssl          Skip SSL certificate setup
    --clean             Clean existing containers and volumes

EXAMPLES:
    $0                  # Full production setup
    $0 -e development   # Development setup
    $0 --clean          # Clean setup (removes existing data)

This script will:
1. Check system requirements
2. Create project structure
3. Set up environment variables
4. Generate SSL certificates
5. Build Docker images
6. Initialize database
7. Set up monitoring
8. Start all services

EOF
}

# Main function
main() {
    local skip_build=false
    local skip_db=false
    local skip_ssl=false
    local clean_setup=false
    
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_usage
                exit 0
                ;;
            -e|--env)
                ENVIRONMENT="$2"
                shift 2
                ;;
            --skip-build)
                skip_build=true
                shift
                ;;
            --skip-db)
                skip_db=true
                shift
                ;;
            --skip-ssl)
                skip_ssl=true
                shift
                ;;
            --clean)
                clean_setup=true
                shift
                ;;
            *)
                log_error "Unknown option: $1"
                show_usage
                exit 1
                ;;
        esac
    done
    
    # Set error handler
    trap cleanup_on_error ERR
    
    echo -e "${BOLD}${BLUE}Wacon Scraping Project Initialization${NC}"
    echo "Environment: ${ENVIRONMENT}"
    echo "Timestamp: $(date)"
    echo
    
    # Clean setup if requested
    if [[ "${clean_setup}" == "true" ]]; then
        log_header "Cleaning Existing Setup"
        docker-compose down -v --remove-orphans >/dev/null 2>&1 || true
        docker system prune -f >/dev/null 2>&1 || true
        log_success "Cleaned existing setup"
    fi
    
    # Run setup steps
    check_requirements
    create_project_structure
    setup_environment
    
    if [[ "${skip_ssl}" == "false" ]]; then
        setup_ssl
    fi
    
    if [[ "${skip_build}" == "false" ]]; then
        build_images
    fi
    
    if [[ "${skip_db}" == "false" ]]; then
        init_database
    fi
    
    setup_monitoring
    start_services
    setup_cron
    show_final_status
    
    log_success "Wacon Scraping initialization completed successfully!"
}

# Execute main function with all arguments
main "$@"
