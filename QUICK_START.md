# Quick Start Guide - Wacon Scraping Project

## Prerequisites
- Docker and Docker Compose installed
- `.env` file configured (see `.env.production` for example)

## Quick Start - Development Mode

### 1. Create .env file
```bash
cat > .env << 'EOF'
# Development Configuration
DEBUG=True
SECRET_KEY=your-secret-key-change-this
ALLOWED_HOSTS=localhost,127.0.0.1

# Redis
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0

# Telegram Bot (optional)
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here

# Superuser (optional - for auto-creation)
DJANGO_SUPERUSER_EMAIL=admin@example.com
DJANGO_SUPERUSER_PASSWORD=admin123
DJANGO_SUPERUSER_USERNAME=admin
DJANGO_SUPERUSER_TELEGRAM_ID=admin
EOF
```

### 2. Build and Run
```bash
# Start all services
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build

# Watch logs
docker-compose logs -f django

# Wait for "Django application setup completed!"
```

### 3. Access the Application
- **Web Interface**: http://localhost:8000
- **Admin Panel**: http://localhost:8000/admin
- **API Health Check**: http://localhost:8000/health/

### 4. Create Superuser (if not using env vars)
```bash
docker-compose exec django python manage.py createsuperuser
```

## Quick Start - Production Mode

### 1. Configure Environment
```bash
# Copy and edit production env file
cp .env.production .env
nano .env  # Edit with your actual values
```

### 2. Generate SSL Certificates (if using HTTPS)
```bash
./generate-ssl.sh
```

### 3. Build and Deploy
```bash
# Start production stack
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

# Check logs
docker-compose logs -f
```

### 4. Verify Services
```bash
# Check service health
docker-compose ps

# All services should show "healthy" status
```

## Useful Commands

### View Logs
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f django
docker-compose logs -f celery
docker-compose logs -f redis
```

### Restart Services
```bash
# Restart all
docker-compose restart

# Restart specific service
docker-compose restart django
```

### Run Django Commands
```bash
# Create migrations
docker-compose exec django python manage.py makemigrations

# Apply migrations
docker-compose exec django python manage.py migrate

# Create superuser
docker-compose exec django python manage.py createsuperuser

# Collect static files
docker-compose exec django python manage.py collectstatic --noinput

# Django shell
docker-compose exec django python manage.py shell
```

### Celery Commands
```bash
# View Celery workers
docker-compose exec celery celery -A scraper.celery_config inspect active

# View scheduled tasks
docker-compose exec celery celery -A scraper.celery_config inspect scheduled

# Purge all tasks
docker-compose exec celery celery -A scraper.celery_config purge
```

### Database Commands
```bash
# Backup database (SQLite - development)
docker-compose exec django python manage.py dumpdata > backup.json

# Backup database (PostgreSQL - production)
docker-compose exec db pg_dump -U postgres wacon_scraping > backup.sql

# Reset database (DANGER - deletes all data!)
docker-compose down -v
docker-compose up -d
```

### Cleanup
```bash
# Stop all services
docker-compose down

# Stop and remove volumes (WARNING: deletes data!)
docker-compose down -v

# Remove all containers and images
docker-compose down --rmi all -v
```

## Troubleshooting

### Issue: "No module named 'django'"
**Solution**: Django is installed in Docker, not on host. Always run commands inside Docker:
```bash
docker-compose exec django python manage.py <command>
```

### Issue: "Port already in use"
**Solution**: Change port in docker-compose.yml or stop conflicting service:
```bash
# Find process using port 8000
lsof -i :8000
# Kill the process or change port
```

### Issue: Migrations conflict
**Solution**: Reset migrations in development:
```bash
docker-compose down -v
docker-compose up -d
```

### Issue: Celery tasks not running
**Solution**: Check Celery and Redis are running:
```bash
docker-compose ps
docker-compose logs -f celery
docker-compose logs -f redis
```

### Issue: Static files not loading
**Solution**: Collect static files:
```bash
docker-compose exec django python manage.py collectstatic --noinput
docker-compose restart nginx
```

## Project URLs

After starting the project, you can access:

- **Homepage**: http://localhost:8000/
- **Admin Panel**: http://localhost:8000/admin/
- **Health Check**: http://localhost:8000/health/
- **API Tasks**: http://localhost:8000/api/tasks/
- **User Registration**: http://localhost:8000/users/register/
- **User Login**: http://localhost:8000/users/login/
- **Items List**: http://localhost:8000/items/
- **Partners List**: http://localhost:8000/checker/partners/

## Next Steps

1. ✅ Configure `.env` file
2. ✅ Start Docker containers
3. ✅ Create superuser
4. ✅ Access admin panel
5. Configure Celery beat schedule in admin
6. Add store partners in admin
7. Monitor scraping tasks
8. Configure Telegram bot for notifications

## Support

For detailed information about the refactoring, see `REFACTORING_SUMMARY.md`.

For issues or questions:
1. Check logs: `docker-compose logs -f`
2. Verify configuration in `.env`
3. Review `REFACTORING_SUMMARY.md`
4. Check Django errors in admin panel
