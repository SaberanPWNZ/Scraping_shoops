#!/bin/bash
# Wacon Scraping Monitoring Script
# Comprehensive monitoring and alerting for production deployment

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${SCRIPT_DIR}/logs"
ALERT_LOG="${LOG_DIR}/alerts.log"
MONITOR_LOG="${LOG_DIR}/monitor.log"
HEALTH_CHECK_URL="http://localhost:8000/health/"
TELEGRAM_BOT_TOKEN="${TELEGRAM_BOT_TOKEN:-}"
TELEGRAM_CHAT_ID="${TELEGRAM_CHAT_ID:-}"
SLACK_WEBHOOK_URL="${SLACK_WEBHOOK_URL:-}"
EMAIL_ALERTS="${EMAIL_ALERTS:-false}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Ensure log directory exists
mkdir -p "${LOG_DIR}"

# Logging functions
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "${MONITOR_LOG}"
}

log_alert() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ALERT: $*" | tee -a "${ALERT_LOG}" "${MONITOR_LOG}"
}

# Alert functions
send_telegram_alert() {
    if [[ -n "${TELEGRAM_BOT_TOKEN}" && -n "${TELEGRAM_CHAT_ID}" ]]; then
        local message="🚨 Wacon Scraping Alert: $1"
        curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
            -d chat_id="${TELEGRAM_CHAT_ID}" \
            -d text="${message}" \
            -d parse_mode="HTML" > /dev/null || true
    fi
}

send_slack_alert() {
    if [[ -n "${SLACK_WEBHOOK_URL}" ]]; then
        local message="🚨 Wacon Scraping Alert: $1"
        curl -s -X POST "${SLACK_WEBHOOK_URL}" \
            -H 'Content-type: application/json' \
            --data "{\"text\":\"${message}\"}" > /dev/null || true
    fi
}

send_email_alert() {
    if [[ "${EMAIL_ALERTS}" == "true" && -n "${EMAIL_TO:-}" ]]; then
        echo "$1" | mail -s "Wacon Scraping Alert" "${EMAIL_TO}" || true
    fi
}

send_alert() {
    local message="$1"
    log_alert "${message}"
    send_telegram_alert "${message}"
    send_slack_alert "${message}"
    send_email_alert "${message}"
}

# Docker service status check
check_docker_services() {
    echo -e "${BLUE}Checking Docker services...${NC}"
    
    local services=("django" "redis" "celery" "celery_beat" "nginx")
    local failed_services=()
    
    for service in "${services[@]}"; do
        if docker-compose ps | grep -q "${service}.*Up"; then
            echo -e "✓ ${service}: ${GREEN}Running${NC}"
        else
            echo -e "✗ ${service}: ${RED}Not running${NC}"
            failed_services+=("${service}")
        fi
    done
    
    if [[ ${#failed_services[@]} -gt 0 ]]; then
        send_alert "Docker services down: ${failed_services[*]}"
        return 1
    fi
    
    return 0
}

# Health endpoint check
check_health_endpoint() {
    echo -e "${BLUE}Checking health endpoint...${NC}"
    
    local response
    local http_code
    
    if response=$(curl -s -w "%{http_code}" "${HEALTH_CHECK_URL}" --max-time 30 2>/dev/null); then
        http_code="${response: -3}"
        response_body="${response%???}"
        
        if [[ "${http_code}" == "200" ]]; then
            echo -e "✓ Health endpoint: ${GREEN}OK (${http_code})${NC}"
            
            # Parse JSON response for detailed status
            if command -v jq >/dev/null 2>&1; then
                local overall_status
                overall_status=$(echo "${response_body}" | jq -r '.overall_status // "unknown"')
                
                if [[ "${overall_status}" != "healthy" ]]; then
                    send_alert "Health check reports unhealthy status: ${overall_status}"
                    return 1
                fi
            fi
            
            return 0
        else
            echo -e "✗ Health endpoint: ${RED}HTTP ${http_code}${NC}"
            send_alert "Health endpoint returned HTTP ${http_code}"
            return 1
        fi
    else
        echo -e "✗ Health endpoint: ${RED}Connection failed${NC}"
        send_alert "Health endpoint connection failed"
        return 1
    fi
}

# Database connectivity check
check_database() {
    echo -e "${BLUE}Checking database connectivity...${NC}"
    
    if docker-compose exec -T db pg_isready -U postgres >/dev/null 2>&1; then
        echo -e "✓ Database: ${GREEN}Connected${NC}"
        
        # Check database size and connections
        local db_info
        db_info=$(docker-compose exec -T db psql -U postgres -d wacon_scraping -t -c "
            SELECT 
                pg_size_pretty(pg_database_size('wacon_scraping')) as size,
                (SELECT count(*) FROM pg_stat_activity WHERE datname='wacon_scraping') as connections;
        " 2>/dev/null || echo "Unknown Unknown")
        
        echo "  Database size: $(echo "${db_info}" | awk '{print $1}')"
        echo "  Active connections: $(echo "${db_info}" | awk '{print $2}')"
        
        return 0
    else
        echo -e "✗ Database: ${RED}Connection failed${NC}"
        send_alert "Database connection failed"
        return 1
    fi
}

# Redis connectivity check
check_redis() {
    echo -e "${BLUE}Checking Redis connectivity...${NC}"
    
    if docker-compose exec -T redis redis-cli ping >/dev/null 2>&1; then
        echo -e "✓ Redis: ${GREEN}Connected${NC}"
        
        # Check Redis memory usage
        local memory_info
        memory_info=$(docker-compose exec -T redis redis-cli info memory | grep used_memory_human: | cut -d: -f2 | tr -d '\r')
        echo "  Memory usage: ${memory_info}"
        
        return 0
    else
        echo -e "✗ Redis: ${RED}Connection failed${NC}"
        send_alert "Redis connection failed"
        return 1
    fi
}

# Celery workers check
check_celery_workers() {
    echo -e "${BLUE}Checking Celery workers...${NC}"
    
    local worker_status
    worker_status=$(docker-compose exec -T celery celery -A scraper inspect active 2>/dev/null || echo "failed")
    
    if [[ "${worker_status}" != "failed" && "${worker_status}" != *"ERROR"* ]]; then
        echo -e "✓ Celery workers: ${GREEN}Active${NC}"
        
        # Count active workers
        local worker_count
        worker_count=$(echo "${worker_status}" | grep -c "celery@" || echo "0")
        echo "  Active workers: ${worker_count}"
        
        return 0
    else
        echo -e "✗ Celery workers: ${RED}Not responding${NC}"
        send_alert "Celery workers not responding"
        return 1
    fi
}

# Disk space check
check_disk_space() {
    echo -e "${BLUE}Checking disk space...${NC}"
    
    local usage
    usage=$(df / | awk 'NR==2 {print $5}' | sed 's/%//')
    
    if [[ "${usage}" -lt 90 ]]; then
        echo -e "✓ Disk space: ${GREEN}${usage}% used${NC}"
        return 0
    elif [[ "${usage}" -lt 95 ]]; then
        echo -e "⚠ Disk space: ${YELLOW}${usage}% used${NC}"
        send_alert "Disk space warning: ${usage}% used"
        return 1
    else
        echo -e "✗ Disk space: ${RED}${usage}% used${NC}"
        send_alert "Disk space critical: ${usage}% used"
        return 1
    fi
}

# Memory usage check
check_memory() {
    echo -e "${BLUE}Checking memory usage...${NC}"
    
    if command -v free >/dev/null 2>&1; then
        local memory_usage
        memory_usage=$(free | awk 'NR==2{printf "%.0f", $3*100/$2}')
        
        if [[ "${memory_usage}" -lt 85 ]]; then
            echo -e "✓ Memory: ${GREEN}${memory_usage}% used${NC}"
            return 0
        elif [[ "${memory_usage}" -lt 95 ]]; then
            echo -e "⚠ Memory: ${YELLOW}${memory_usage}% used${NC}"
            send_alert "Memory usage warning: ${memory_usage}% used"
            return 1
        else
            echo -e "✗ Memory: ${RED}${memory_usage}% used${NC}"
            send_alert "Memory usage critical: ${memory_usage}% used"
            return 1
        fi
    else
        echo -e "ℹ Memory: ${BLUE}Monitoring not available${NC}"
        return 0
    fi
}

# Log file monitoring
check_error_logs() {
    echo -e "${BLUE}Checking for recent errors...${NC}"
    
    local error_count=0
    local log_files=("${LOG_DIR}/django.log" "/var/log/nginx/error.log")
    
    for log_file in "${log_files[@]}"; do
        if [[ -f "${log_file}" ]]; then
            # Check for errors in the last 5 minutes
            local recent_errors
            recent_errors=$(find "${log_file}" -mmin -5 -exec grep -i "error\|critical\|fatal" {} \; 2>/dev/null | wc -l || echo "0")
            
            if [[ "${recent_errors}" -gt 0 ]]; then
                echo -e "⚠ ${log_file}: ${YELLOW}${recent_errors} recent errors${NC}"
                error_count=$((error_count + recent_errors))
            fi
        fi
    done
    
    if [[ "${error_count}" -eq 0 ]]; then
        echo -e "✓ Error logs: ${GREEN}No recent errors${NC}"
        return 0
    else
        echo -e "⚠ Error logs: ${YELLOW}${error_count} recent errors found${NC}"
        if [[ "${error_count}" -gt 10 ]]; then
            send_alert "High error rate detected: ${error_count} errors in last 5 minutes"
            return 1
        fi
        return 0
    fi
}

# SSL certificate check
check_ssl_certificates() {
    echo -e "${BLUE}Checking SSL certificates...${NC}"
    
    local cert_file="/etc/nginx/ssl/cert.pem"
    
    if [[ -f "${cert_file}" ]]; then
        local expiry_date
        expiry_date=$(openssl x509 -enddate -noout -in "${cert_file}" 2>/dev/null | cut -d= -f 2)
        
        if [[ -n "${expiry_date}" ]]; then
            local expiry_timestamp
            expiry_timestamp=$(date -d "${expiry_date}" +%s 2>/dev/null || echo "0")
            local current_timestamp
            current_timestamp=$(date +%s)
            local days_until_expiry
            days_until_expiry=$(( (expiry_timestamp - current_timestamp) / 86400 ))
            
            if [[ "${days_until_expiry}" -gt 30 ]]; then
                echo -e "✓ SSL certificate: ${GREEN}Valid for ${days_until_expiry} days${NC}"
                return 0
            elif [[ "${days_until_expiry}" -gt 7 ]]; then
                echo -e "⚠ SSL certificate: ${YELLOW}Expires in ${days_until_expiry} days${NC}"
                send_alert "SSL certificate expires in ${days_until_expiry} days"
                return 1
            else
                echo -e "✗ SSL certificate: ${RED}Expires in ${days_until_expiry} days${NC}"
                send_alert "SSL certificate expires soon: ${days_until_expiry} days"
                return 1
            fi
        fi
    else
        echo -e "ℹ SSL certificate: ${BLUE}Not configured${NC}"
        return 0
    fi
}

# Backup verification
check_backups() {
    echo -e "${BLUE}Checking backup status...${NC}"
    
    local backup_dir="${SCRIPT_DIR}/backups"
    
    if [[ -d "${backup_dir}" ]]; then
        local latest_backup
        latest_backup=$(find "${backup_dir}" -name "*.sql" -mtime -1 | head -1)
        
        if [[ -n "${latest_backup}" ]]; then
            echo -e "✓ Database backup: ${GREEN}Recent backup found${NC}"
            echo "  Latest: $(basename "${latest_backup}")"
            return 0
        else
            echo -e "⚠ Database backup: ${YELLOW}No recent backup found${NC}"
            send_alert "No database backup found in last 24 hours"
            return 1
        fi
    else
        echo -e "ℹ Database backup: ${BLUE}Backup directory not configured${NC}"
        return 0
    fi
}

# Performance metrics
collect_performance_metrics() {
    echo -e "${BLUE}Collecting performance metrics...${NC}"
    
    local metrics_file="${LOG_DIR}/metrics.json"
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    
    # Collect various metrics
    local cpu_usage
    cpu_usage=$(top -bn1 | grep "Cpu(s)" | awk '{print $2}' | sed 's/%us,//' || echo "0")
    
    local load_average
    load_average=$(uptime | awk -F'load average:' '{print $2}' | awk '{print $1}' | sed 's/,//' || echo "0")
    
    local disk_io
    disk_io=$(iostat -d 1 1 2>/dev/null | tail -1 | awk '{print $4}' || echo "0")
    
    # Create metrics JSON
    cat > "${metrics_file}" << EOF
{
    "timestamp": "${timestamp}",
    "cpu_usage": "${cpu_usage}",
    "load_average": "${load_average}",
    "disk_io": "${disk_io}",
    "docker_containers": $(docker ps -q | wc -l),
    "uptime_seconds": $(awk '{print int($1)}' /proc/uptime 2>/dev/null || echo "0")
}
EOF
    
    echo -e "✓ Metrics: ${GREEN}Collected and saved${NC}"
    echo "  CPU usage: ${cpu_usage}%"
    echo "  Load average: ${load_average}"
}

# Main monitoring function
run_monitoring() {
    echo "===========================================" 
    echo "Wacon Scraping System Monitoring"
    echo "Started at: $(date)"
    echo "==========================================="
    
    local failed_checks=0
    local checks=(
        "check_docker_services"
        "check_health_endpoint"
        "check_database"
        "check_redis"
        "check_celery_workers"
        "check_disk_space"
        "check_memory"
        "check_error_logs"
        "check_ssl_certificates"
        "check_backups"
    )
    
    for check in "${checks[@]}"; do
        if ! ${check}; then
            failed_checks=$((failed_checks + 1))
        fi
        echo
    done
    
    # Collect performance metrics
    collect_performance_metrics
    
    echo "==========================================="
    if [[ "${failed_checks}" -eq 0 ]]; then
        echo -e "Overall status: ${GREEN}ALL SYSTEMS HEALTHY${NC}"
        log "Monitoring completed successfully - all systems healthy"
    else
        echo -e "Overall status: ${RED}${failed_checks} ISSUES DETECTED${NC}"
        log "Monitoring completed with ${failed_checks} issues detected"
    fi
    echo "Completed at: $(date)"
    echo "==========================================="
    
    return ${failed_checks}
}

# Usage information
show_usage() {
    cat << EOF
Usage: $0 [OPTIONS]

OPTIONS:
    -h, --help          Show this help message
    -c, --continuous    Run monitoring continuously (every 5 minutes)
    -q, --quiet         Quiet mode (only errors and alerts)
    --no-alerts         Disable alert notifications
    --health-only       Run only health endpoint check
    --docker-only       Run only Docker services check

ENVIRONMENT VARIABLES:
    TELEGRAM_BOT_TOKEN  Telegram bot token for alerts
    TELEGRAM_CHAT_ID    Telegram chat ID for alerts
    SLACK_WEBHOOK_URL   Slack webhook URL for alerts
    EMAIL_ALERTS        Enable email alerts (true/false)
    EMAIL_TO            Email address for alerts

EXAMPLES:
    $0                  Run monitoring once
    $0 -c               Run continuous monitoring
    $0 --health-only    Check only health endpoint
    $0 --no-alerts      Run without sending alerts

EOF
}

# Command line parsing
CONTINUOUS=false
QUIET=false
NO_ALERTS=false
HEALTH_ONLY=false
DOCKER_ONLY=false

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_usage
            exit 0
            ;;
        -c|--continuous)
            CONTINUOUS=true
            shift
            ;;
        -q|--quiet)
            QUIET=true
            shift
            ;;
        --no-alerts)
            NO_ALERTS=true
            shift
            ;;
        --health-only)
            HEALTH_ONLY=true
            shift
            ;;
        --docker-only)
            DOCKER_ONLY=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Disable alerts if requested
if [[ "${NO_ALERTS}" == "true" ]]; then
    send_alert() { :; }
fi

# Redirect output if quiet mode
if [[ "${QUIET}" == "true" ]]; then
    exec > /dev/null
fi

# Run specific checks if requested
if [[ "${HEALTH_ONLY}" == "true" ]]; then
    check_health_endpoint
    exit $?
elif [[ "${DOCKER_ONLY}" == "true" ]]; then
    check_docker_services
    exit $?
fi

# Main execution
if [[ "${CONTINUOUS}" == "true" ]]; then
    log "Starting continuous monitoring mode"
    
    while true; do
        run_monitoring
        echo "Sleeping for 5 minutes..."
        sleep 300
    done
else
    run_monitoring
    exit $?
fi