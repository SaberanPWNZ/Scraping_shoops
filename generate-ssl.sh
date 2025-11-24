#!/bin/bash
# SSL Certificate Generation Script for Wacon Scraping
# Supports both self-signed certificates for development and Let's Encrypt for production

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SSL_DIR="${SCRIPT_DIR}/nginx/ssl"
DOMAIN="${DOMAIN:-localhost}"
EMAIL="${EMAIL:-admin@${DOMAIN}}"
ENVIRONMENT="${ENVIRONMENT:-development}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging
log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $*"
}

log_success() {
    echo -e "${GREEN}[$(date '+%Y-%m-%d %H:%M:%S')] SUCCESS:${NC} $*"
}

log_warning() {
    echo -e "${YELLOW}[$(date '+%Y-%m-%d %H:%M:%S')] WARNING:${NC} $*"
}

log_error() {
    echo -e "${RED}[$(date '+%Y-%m-%d %H:%M:%S')] ERROR:${NC} $*" >&2
}

# Create SSL directory
create_ssl_dir() {
    if [[ ! -d "${SSL_DIR}" ]]; then
        mkdir -p "${SSL_DIR}"
        log "Created SSL directory: ${SSL_DIR}"
    fi
}

# Generate self-signed certificate
generate_self_signed() {
    local domain="$1"
    local days="${2:-365}"
    
    log "Generating self-signed certificate for ${domain}..."
    
    # Create private key
    openssl genrsa -out "${SSL_DIR}/private.key" 2048
    
    # Create certificate signing request configuration
    cat > "${SSL_DIR}/cert.conf" << EOF
[req]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = v3_req

[dn]
C=UA
ST=Ukraine
L=Kyiv
O=Wacon Scraping
OU=IT Department
CN=${domain}

[v3_req]
basicConstraints = CA:FALSE
keyUsage = keyEncipherment, dataEncipherment
subjectAltName = @alt_names

[alt_names]
DNS.1 = ${domain}
DNS.2 = www.${domain}
DNS.3 = localhost
DNS.4 = 127.0.0.1
IP.1 = 127.0.0.1
IP.2 = ::1
EOF
    
    # Generate certificate
    openssl req -new -x509 -key "${SSL_DIR}/private.key" \
        -out "${SSL_DIR}/cert.pem" \
        -days "${days}" \
        -config "${SSL_DIR}/cert.conf" \
        -extensions v3_req
    
    # Create combined certificate file
    cat "${SSL_DIR}/cert.pem" > "${SSL_DIR}/fullchain.pem"
    
    # Set proper permissions
    chmod 600 "${SSL_DIR}/private.key"
    chmod 644 "${SSL_DIR}/cert.pem" "${SSL_DIR}/fullchain.pem"
    
    log_success "Self-signed certificate generated successfully"
    log "Certificate: ${SSL_DIR}/cert.pem"
    log "Private key: ${SSL_DIR}/private.key"
    log "Full chain: ${SSL_DIR}/fullchain.pem"
    
    # Display certificate information
    display_certificate_info "${SSL_DIR}/cert.pem"
}

# Generate Let's Encrypt certificate
generate_letsencrypt() {
    local domain="$1"
    local email="$2"
    
    log "Generating Let's Encrypt certificate for ${domain}..."
    
    # Check if certbot is installed
    if ! command -v certbot >/dev/null 2>&1; then
        log_error "Certbot not found. Installing..."
        
        if [[ "$(uname)" == "Darwin" ]]; then
            # macOS
            if command -v brew >/dev/null 2>&1; then
                brew install certbot
            else
                log_error "Homebrew not found. Please install certbot manually."
                return 1
            fi
        elif [[ -f /etc/debian_version ]]; then
            # Debian/Ubuntu
            sudo apt-get update
            sudo apt-get install -y certbot
        elif [[ -f /etc/redhat-release ]]; then
            # RHEL/CentOS
            sudo yum install -y certbot || sudo dnf install -y certbot
        else
            log_error "Unsupported OS. Please install certbot manually."
            return 1
        fi
    fi
    
    # Stop nginx if running
    if docker-compose ps nginx | grep -q "Up"; then
        log "Stopping nginx for certificate generation..."
        docker-compose stop nginx
        local restart_nginx=true
    else
        local restart_nginx=false
    fi
    
    # Generate certificate using standalone mode
    log "Requesting certificate from Let's Encrypt..."
    if certbot certonly \
        --standalone \
        --email "${email}" \
        --agree-tos \
        --no-eff-email \
        --domains "${domain}" \
        --cert-path "${SSL_DIR}/cert.pem" \
        --key-path "${SSL_DIR}/private.key" \
        --fullchain-path "${SSL_DIR}/fullchain.pem" \
        --config-dir "${SSL_DIR}/config" \
        --work-dir "${SSL_DIR}/work" \
        --logs-dir "${SSL_DIR}/logs"; then
        
        log_success "Let's Encrypt certificate generated successfully"
        
        # Copy certificates to SSL directory
        local cert_dir="/etc/letsencrypt/live/${domain}"
        if [[ -d "${cert_dir}" ]]; then
            cp "${cert_dir}/cert.pem" "${SSL_DIR}/"
            cp "${cert_dir}/privkey.pem" "${SSL_DIR}/private.key"
            cp "${cert_dir}/fullchain.pem" "${SSL_DIR}/"
            
            # Set proper permissions
            chmod 600 "${SSL_DIR}/private.key"
            chmod 644 "${SSL_DIR}/cert.pem" "${SSL_DIR}/fullchain.pem"
        fi
        
        # Create renewal script
        create_renewal_script "${domain}" "${email}"
        
    else
        log_error "Failed to generate Let's Encrypt certificate"
        
        # Fallback to self-signed
        log_warning "Falling back to self-signed certificate..."
        generate_self_signed "${domain}"
    fi
    
    # Restart nginx if it was running
    if [[ "${restart_nginx}" == "true" ]]; then
        log "Restarting nginx..."
        docker-compose start nginx
    fi
    
    display_certificate_info "${SSL_DIR}/cert.pem"
}

# Create certificate renewal script
create_renewal_script() {
    local domain="$1"
    local email="$2"
    local renewal_script="${SCRIPT_DIR}/renew-ssl.sh"
    
    log "Creating certificate renewal script..."
    
    cat > "${renewal_script}" << EOF
#!/bin/bash
# SSL Certificate Renewal Script for ${domain}
# Run this script monthly via cron

set -euo pipefail

DOMAIN="${domain}"
EMAIL="${email}"
SSL_DIR="${SSL_DIR}"
SCRIPT_DIR="${SCRIPT_DIR}"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] \$*"
}

# Check if certificate needs renewal (30 days before expiry)
if openssl x509 -checkend 2592000 -noout -in "\${SSL_DIR}/cert.pem" >/dev/null 2>&1; then
    log "Certificate is still valid for more than 30 days"
    exit 0
fi

log "Certificate needs renewal, starting renewal process..."

# Stop nginx
docker-compose -f "\${SCRIPT_DIR}/docker-compose.yml" stop nginx

# Renew certificate
if certbot renew \
    --cert-path "\${SSL_DIR}/cert.pem" \
    --key-path "\${SSL_DIR}/private.key" \
    --fullchain-path "\${SSL_DIR}/fullchain.pem" \
    --config-dir "\${SSL_DIR}/config" \
    --work-dir "\${SSL_DIR}/work" \
    --logs-dir "\${SSL_DIR}/logs"; then
    
    log "Certificate renewed successfully"
    
    # Copy renewed certificates
    local cert_dir="/etc/letsencrypt/live/\${DOMAIN}"
    if [[ -d "\${cert_dir}" ]]; then
        cp "\${cert_dir}/cert.pem" "\${SSL_DIR}/"
        cp "\${cert_dir}/privkey.pem" "\${SSL_DIR}/private.key"
        cp "\${cert_dir}/fullchain.pem" "\${SSL_DIR}/"
        
        chmod 600 "\${SSL_DIR}/private.key"
        chmod 644 "\${SSL_DIR}/cert.pem" "\${SSL_DIR}/fullchain.pem"
    fi
    
    # Restart nginx
    docker-compose -f "\${SCRIPT_DIR}/docker-compose.yml" start nginx
    
    log "Certificate renewal completed successfully"
else
    log "Certificate renewal failed"
    
    # Start nginx anyway
    docker-compose -f "\${SCRIPT_DIR}/docker-compose.yml" start nginx
    
    exit 1
fi
EOF
    
    chmod +x "${renewal_script}"
    log_success "Renewal script created: ${renewal_script}"
    
    # Create cron job suggestion
    log "To automate certificate renewal, add this line to your crontab:"
    log "0 3 1 * * ${renewal_script} >/dev/null 2>&1"
}

# Display certificate information
display_certificate_info() {
    local cert_file="$1"
    
    if [[ ! -f "${cert_file}" ]]; then
        log_error "Certificate file not found: ${cert_file}"
        return 1
    fi
    
    log "Certificate Information:"
    echo "========================"
    
    # Subject
    local subject
    subject=$(openssl x509 -subject -noout -in "${cert_file}" | sed 's/subject=//')
    echo "Subject: ${subject}"
    
    # Issuer
    local issuer
    issuer=$(openssl x509 -issuer -noout -in "${cert_file}" | sed 's/issuer=//')
    echo "Issuer: ${issuer}"
    
    # Validity dates
    local not_before
    not_before=$(openssl x509 -startdate -noout -in "${cert_file}" | sed 's/notBefore=//')
    echo "Valid from: ${not_before}"
    
    local not_after
    not_after=$(openssl x509 -enddate -noout -in "${cert_file}" | sed 's/notAfter=//')
    echo "Valid until: ${not_after}"
    
    # Days until expiry
    local expiry_timestamp
    expiry_timestamp=$(date -d "${not_after}" +%s 2>/dev/null || date -j -f "%b %d %H:%M:%S %Y %Z" "${not_after}" +%s 2>/dev/null || echo "0")
    local current_timestamp
    current_timestamp=$(date +%s)
    local days_until_expiry
    days_until_expiry=$(( (expiry_timestamp - current_timestamp) / 86400 ))
    
    if [[ ${days_until_expiry} -gt 30 ]]; then
        echo -e "Days until expiry: ${GREEN}${days_until_expiry}${NC}"
    elif [[ ${days_until_expiry} -gt 7 ]]; then
        echo -e "Days until expiry: ${YELLOW}${days_until_expiry}${NC}"
    else
        echo -e "Days until expiry: ${RED}${days_until_expiry}${NC}"
    fi
    
    # Certificate fingerprint
    local fingerprint
    fingerprint=$(openssl x509 -fingerprint -sha256 -noout -in "${cert_file}" | sed 's/SHA256 Fingerprint=//')
    echo "SHA256 Fingerprint: ${fingerprint}"
    
    # Subject Alternative Names
    local san
    san=$(openssl x509 -text -noout -in "${cert_file}" | grep -A1 "Subject Alternative Name" | tail -1 | sed 's/^[[:space:]]*//' || echo "None")
    echo "Subject Alternative Names: ${san}"
    
    echo "========================"
}

# Verify certificate and key match
verify_certificate() {
    local cert_file="${SSL_DIR}/cert.pem"
    local key_file="${SSL_DIR}/private.key"
    
    if [[ ! -f "${cert_file}" || ! -f "${key_file}" ]]; then
        log_error "Certificate or key file not found"
        return 1
    fi
    
    log "Verifying certificate and key..."
    
    # Get certificate public key hash
    local cert_hash
    cert_hash=$(openssl x509 -pubkey -noout -in "${cert_file}" | openssl pkey -pubin -outform DER | openssl dgst -sha256 -binary | openssl enc -base64)
    
    # Get private key public key hash
    local key_hash
    key_hash=$(openssl pkey -pubout -in "${key_file}" | openssl pkey -pubin -outform DER | openssl dgst -sha256 -binary | openssl enc -base64)
    
    if [[ "${cert_hash}" == "${key_hash}" ]]; then
        log_success "Certificate and private key match"
        return 0
    else
        log_error "Certificate and private key do not match"
        return 1
    fi
}

# Update nginx configuration for SSL
update_nginx_config() {
    local nginx_conf="${SCRIPT_DIR}/nginx/ssl.conf"
    
    log "Creating nginx SSL configuration..."
    
    cat > "${nginx_conf}" << EOF
# SSL Configuration for Wacon Scraping
# Include this file in your main nginx configuration

ssl_certificate /etc/nginx/ssl/fullchain.pem;
ssl_certificate_key /etc/nginx/ssl/private.key;

# SSL Security Settings
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers ECDHE-RSA-AES128-GCM-SHA256:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-RSA-AES128-SHA256:ECDHE-RSA-AES256-SHA384:ECDHE-RSA-AES128-SHA:ECDHE-RSA-AES256-SHA:DHE-RSA-AES128-SHA256:DHE-RSA-AES256-SHA256:DHE-RSA-AES128-SHA:DHE-RSA-AES256-SHA:!aNULL:!eNULL:!EXPORT:!DES:!RC4:!MD5:!PSK:!SRP:!CAMELLIA;
ssl_prefer_server_ciphers off;

# SSL Session Settings
ssl_session_timeout 1d;
ssl_session_cache shared:SSL:50m;
ssl_session_tickets off;

# OCSP Stapling
ssl_stapling on;
ssl_stapling_verify on;
ssl_trusted_certificate /etc/nginx/ssl/fullchain.pem;

# Security Headers
add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload" always;
add_header X-Frame-Options DENY always;
add_header X-Content-Type-Options nosniff always;
add_header X-XSS-Protection "1; mode=block" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;

# DH Parameters (generate with: openssl dhparam -out /etc/nginx/ssl/dhparam.pem 2048)
ssl_dhparam /etc/nginx/ssl/dhparam.pem;
EOF
    
    # Generate DH parameters if they don't exist
    if [[ ! -f "${SSL_DIR}/dhparam.pem" ]]; then
        log "Generating DH parameters (this may take a while)..."
        openssl dhparam -out "${SSL_DIR}/dhparam.pem" 2048
        log_success "DH parameters generated"
    fi
    
    log_success "Nginx SSL configuration created: ${nginx_conf}"
    log "Include this configuration in your main nginx config file"
}

# Show certificate status
show_status() {
    if [[ -f "${SSL_DIR}/cert.pem" ]]; then
        display_certificate_info "${SSL_DIR}/cert.pem"
        verify_certificate
    else
        log_warning "No certificate found in ${SSL_DIR}"
    fi
}

# Show usage
show_usage() {
    cat << EOF
Usage: $0 [OPTIONS] [COMMAND]

COMMANDS:
    generate            Generate SSL certificate (default)
    self-signed         Generate self-signed certificate
    letsencrypt         Generate Let's Encrypt certificate
    renew               Renew existing certificate
    verify              Verify certificate and key
    status              Show certificate status
    nginx-config        Update nginx SSL configuration

OPTIONS:
    -h, --help          Show this help message
    -d, --domain        Domain name (default: localhost)
    -e, --email         Email for Let's Encrypt (default: admin@domain)
    --env               Environment: development|production (default: development)
    --days              Days for self-signed certificate (default: 365)

ENVIRONMENT VARIABLES:
    DOMAIN              Domain name for certificate
    EMAIL               Email address for Let's Encrypt
    ENVIRONMENT         deployment environment

EXAMPLES:
    $0                                          # Generate certificate based on environment
    $0 -d example.com -e admin@example.com     # Generate for specific domain
    $0 self-signed -d localhost                # Generate self-signed certificate
    $0 letsencrypt -d example.com              # Generate Let's Encrypt certificate
    $0 status                                  # Show certificate status
    $0 verify                                  # Verify certificate and key match

EOF
}

# Main function
main() {
    local command="generate"
    local days=365
    
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_usage
                exit 0
                ;;
            -d|--domain)
                DOMAIN="$2"
                shift 2
                ;;
            -e|--email)
                EMAIL="$2"
                shift 2
                ;;
            --env)
                ENVIRONMENT="$2"
                shift 2
                ;;
            --days)
                days="$2"
                shift 2
                ;;
            generate|self-signed|letsencrypt|renew|verify|status|nginx-config)
                command="$1"
                shift
                ;;
            *)
                log_error "Unknown option: $1"
                show_usage
                exit 1
                ;;
        esac
    done
    
    log "SSL Certificate Manager for Wacon Scraping"
    log "Domain: ${DOMAIN}"
    log "Email: ${EMAIL}"
    log "Environment: ${ENVIRONMENT}"
    echo
    
    create_ssl_dir
    
    case "${command}" in
        generate)
            if [[ "${ENVIRONMENT}" == "production" ]]; then
                generate_letsencrypt "${DOMAIN}" "${EMAIL}"
            else
                generate_self_signed "${DOMAIN}" "${days}"
            fi
            update_nginx_config
            ;;
        self-signed)
            generate_self_signed "${DOMAIN}" "${days}"
            update_nginx_config
            ;;
        letsencrypt)
            generate_letsencrypt "${DOMAIN}" "${EMAIL}"
            update_nginx_config
            ;;
        renew)
            if [[ -f "${SSL_DIR}/cert.pem" ]]; then
                # Check if it's a Let's Encrypt certificate
                if openssl x509 -text -noout -in "${SSL_DIR}/cert.pem" | grep -q "Let's Encrypt"; then
                    generate_letsencrypt "${DOMAIN}" "${EMAIL}"
                else
                    log_warning "Certificate is not from Let's Encrypt, regenerating self-signed"
                    generate_self_signed "${DOMAIN}" "${days}"
                fi
            else
                log_error "No certificate found to renew"
                exit 1
            fi
            ;;
        verify)
            verify_certificate
            ;;
        status)
            show_status
            ;;
        nginx-config)
            update_nginx_config
            ;;
        *)
            log_error "Unknown command: ${command}"
            show_usage
            exit 1
            ;;
    esac
}

# Execute main function with all arguments
main "$@"