#!/bin/bash
# entrypoint.sh - Enhanced startup script

set -e  # Exit on error

# Set Python path to include the project root
export PYTHONPATH=/app:$PYTHONPATH

echo "Starting Django application..."

# Ensure data directory exists for SQLite (if used)
mkdir -p /app/data
mkdir -p /app/logs

# Wait for database to be ready (if using PostgreSQL)
if [ "$DJANGO_PRODUCTION" = "True" ] || [ "$DJANGO_PRODUCTION" = "true" ]; then
    echo "Production mode detected. Waiting for PostgreSQL..."
    while ! nc -z db 5432; do
        echo "Waiting for PostgreSQL to be ready..."
        sleep 2
    done
    echo "PostgreSQL is ready!"
fi

echo "Database setup completed!"

# Run migrations (DO NOT run makemigrations in production)
echo "Running database migrations..."
python manage.py migrate --noinput

# Collect static files
echo "Collecting static files..."
python manage.py collectstatic --noinput --clear

# Create superuser from environment variables if provided
if [ -n "$DJANGO_SUPERUSER_EMAIL" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
    echo "Creating superuser from environment variables..."
    python manage.py shell << EOF
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(email='$DJANGO_SUPERUSER_EMAIL').exists():
    User.objects.create_superuser(
        email='$DJANGO_SUPERUSER_EMAIL',
        password='$DJANGO_SUPERUSER_PASSWORD',
        telegram_id='${DJANGO_SUPERUSER_TELEGRAM_ID:-admin}',
        username='${DJANGO_SUPERUSER_USERNAME:-admin}'
    )
    print('Superuser created successfully')
else:
    print('Superuser already exists')
EOF
else
    echo "No superuser credentials provided in environment variables. Skipping superuser creation."
    echo "Set DJANGO_SUPERUSER_EMAIL and DJANGO_SUPERUSER_PASSWORD to create a superuser."
fi

echo "Django application setup completed!"

# Execute the main command
exec "$@"

