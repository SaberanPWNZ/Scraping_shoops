#!/bin/bash
# Quick build and deploy script

set -e

echo "🚀 Starting optimized Docker build and deployment..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if .env file exists
if [ ! -f .env ]; then
    print_warning ".env file not found, copying from .env.example"
    if [ -f .env.example ]; then
        cp .env.example .env
        print_status ".env file created from template"
    else
        print_error ".env.example not found. Please create .env file manually."
        exit 1
    fi
fi

# Stop existing containers
print_status "Stopping existing containers..."
docker-compose down --remove-orphans

# Remove old images (optional - comment out to speed up builds)
print_status "Cleaning up old images..."
docker system prune -f --volumes

# Build images with optimizations
print_status "Building optimized Docker images..."
docker-compose build --parallel --compress

# Start services
print_status "Starting services..."
docker-compose up -d

# Wait for services to be healthy
print_status "Waiting for services to be ready..."
sleep 10

# Check service health
print_status "Checking service health..."
docker-compose ps

# Show logs for debugging
print_status "Showing recent logs..."
docker-compose logs --tail=20

# Final status
if docker-compose ps | grep -q "Up"; then
    print_status "✅ Deployment successful!"
    echo ""
    echo "Services available at:"
    echo "🌐 Django: http://localhost:8000"
    echo "📊 Redis: localhost:6379"
    echo ""
    echo "Useful commands:"
    echo "📋 View logs: docker-compose logs -f [service_name]"
    echo "🔧 Execute command: docker-compose exec django python manage.py [command]"
    echo "🛑 Stop services: docker-compose down"
else
    print_error "❌ Some services failed to start. Check logs with: docker-compose logs"
    exit 1
fi
