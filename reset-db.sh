#!/bin/bash
# reset-db.sh - Reset Django database and migrations

set -e  # Exit on error

echo "Resetting Django database and migrations..."

# Remove SQLite database if it exists
if [ -f "/app/db.sqlite3" ]; then
    echo "Removing existing SQLite database..."
    rm -f /app/db.sqlite3
fi

# Create fresh migrations for all apps
echo "Creating fresh migrations..."
python manage.py makemigrations users --noinput
python manage.py makemigrations items --noinput
python manage.py makemigrations scraper --noinput

# Run migrations
echo "Running migrations..."
python manage.py migrate --noinput

echo "Database reset completed successfully!"
