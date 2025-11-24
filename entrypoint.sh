#!/bin/bash
# entrypoint.sh - Enhanced startup script

set -e  # Exit on error

# Set Python path to include the project root
export PYTHONPATH=/app:$PYTHONPATH

echo "Starting Django application..."

# Ensure data directory exists
mkdir -p /app/data

# Set up database (SQLite)
echo "Setting up SQLite database..."

# Simple approach: if migration error occurs, reset and try again
echo "Checking migration state..."
if ! python manage.py migrate --check --verbosity=0 2>/dev/null; then
    echo "⚠️  Migration conflicts detected. Resetting database..."
    if [ -f "/app/data/db.sqlite3" ]; then
        rm -f /app/data/db.sqlite3
        echo "✅ Old database removed"
    fi
fi

echo "Database setup completed!"

# Run migrations
echo "Running database migrations..."

# First, create any missing migrations
echo "Creating migrations for all apps..."
python manage.py makemigrations --noinput

# Then run the migrations
python manage.py migrate --noinput

# Collect static files
echo "Collecting static files..."
python manage.py collectstatic --noinput --clear

# Create superuser if it doesn't exist
echo "Creating superuser if needed..."
python manage.py shell << EOF
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(email='admin@example.com').exists():
    User.objects.create_superuser(
        email='admin@example.com',
        password='admin123',
        telegram_id='admin_telegram',
        username='admin'
    )
    print('Superuser created: admin@example.com/admin123')
else:
    print('Superuser already exists')
EOF

echo "Django application setup completed!"

# Execute the main command
exec "$@"

