import os
from django.core.management.base import BaseCommand
from django.core.management import execute_from_command_line
from django.conf import settings


class Command(BaseCommand):
    help = "Reset database and migrations to fix migration conflicts"

    def handle(self, *args, **options):
        self.stdout.write("Resetting database and migrations...")

        # Remove SQLite database
        db_path = "/app/data/db.sqlite3"  # Use fixed path for Docker
        if os.path.exists(db_path):
            os.remove(db_path)
            self.stdout.write(f"Removed database: {db_path}")

        # Ensure data directory exists
        os.makedirs("/app/data", exist_ok=True)

        # Create fresh migrations
        self.stdout.write("Creating fresh migrations...")
        execute_from_command_line(["manage.py", "makemigrations", "users", "--noinput"])
        execute_from_command_line(["manage.py", "makemigrations", "items", "--noinput"])
        execute_from_command_line(
            ["manage.py", "makemigrations", "scraper", "--noinput"]
        )

        # Run migrations
        self.stdout.write("Running migrations...")
        execute_from_command_line(["manage.py", "migrate", "--noinput"])

        self.stdout.write(self.style.SUCCESS("Database reset completed successfully!"))
