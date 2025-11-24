#!/bin/bash
# Quick fix for migration consistency issues

echo "🔧 Fixing Django migration consistency..."

# Remove the existing problematic database
if [ -f "db.sqlite3" ]; then
    echo "📂 Removing existing database file..."
    rm -f db.sqlite3
    echo "✅ Database file removed"
fi

# Stop any running containers to ensure clean restart
echo "🛑 Stopping any running containers..."
docker compose down

# Remove any existing volumes that might have migration conflicts
echo "🗑️  Removing Docker volumes..."
docker compose down --volumes

echo "✅ Migration issue fixed! You can now run:"
echo "   docker compose up -d --build"
