#!/usr/bin/env python3
"""
Health checks for Wacon Scraping services
Provides comprehensive health monitoring for all application components
"""

import os
import sys
import time
import json


# Custom exceptions for better error handling
class DatabaseConnectionError(Exception):
    """Raised when database connection fails"""


class RedisConnectionError(Exception):
    """Raised when Redis connection fails"""


class CeleryWorkerError(Exception):
    """Raised when Celery workers are not available"""


class CacheOperationError(Exception):
    """Raised when cache operations fail"""


class HealthChecker:
    """Comprehensive health checking for all services"""

    def __init__(self):
        self.results = {}
        self.overall_status = True

    def check_database(self):
        """Check PostgreSQL database connectivity and performance"""
        try:
            from django.db import connection, transaction

            start_time = time.time()

            # Test basic connectivity
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()

            # Test transaction capability
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT COUNT(*) FROM django_migrations")
                    result = cursor.fetchone()
                    migrations_count = result[0] if result else 0

            response_time = (time.time() - start_time) * 1000

            self.results["database"] = {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "migrations_count": migrations_count,
                "details": "Database connection and transactions working",
            }

        except (DatabaseConnectionError, ImportError) as e:
            self.results["database"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Database connectivity failed",
            }
            self.overall_status = False

    def check_redis(self):
        """Check Redis connectivity and performance"""
        try:
            import redis
            from django.core.cache import cache
            from django.conf import settings

            start_time = time.time()

            # Test Django cache
            cache.set("health_check", "test_value", 30)
            cached_value = cache.get("health_check")

            if cached_value != "test_value":
                raise CacheOperationError("Cache set/get failed")

            # Test direct Redis connection
            redis_url = getattr(settings, "REDIS_URL", "redis://localhost:6379/0")
            redis_client = redis.Redis.from_url(redis_url)
            redis_client.ping()
            redis_info = redis_client.info()

            response_time = (time.time() - start_time) * 1000

            self.results["redis"] = {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "memory_usage": redis_info.get("used_memory_human", "unknown"),
                "connected_clients": redis_info.get("connected_clients", 0),
                "details": "Redis connection and caching working",
            }

        except (RedisConnectionError, CacheOperationError, ImportError) as e:
            self.results["redis"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Redis connectivity failed",
            }
            self.overall_status = False

    def check_celery(self):
        """Check Celery worker and beat status"""
        try:
            from celery import Celery

            # Initialize Celery app
            celery_app = Celery("scraper")
            celery_app.config_from_object("django.conf:settings", namespace="CELERY")

            # Check active workers
            inspect = celery_app.control.inspect()
            active_workers = inspect.active() or {}

            if not active_workers:
                raise CeleryWorkerError("No active Celery workers found")

            # Check scheduled tasks
            scheduled_tasks = inspect.scheduled() or {}

            self.results["celery"] = {
                "status": "healthy",
                "active_workers": len(active_workers),
                "worker_names": list(active_workers.keys()),
                "scheduled_tasks_count": sum(
                    len(tasks) for tasks in scheduled_tasks.values()
                ),
                "details": "Celery workers and task execution working",
            }

        except (CeleryWorkerError, ImportError) as e:
            self.results["celery"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Celery connectivity or task execution failed",
            }
            self.overall_status = False

    def check_django_app(self):
        """Check Django application health"""
        try:
            from django.test import Client
            from django.conf import settings

            start_time = time.time()

            # Test URL resolution and view loading
            client = Client()

            # Test main pages
            test_urls = [
                "/",
            ]

            successful_urls = 0
            for url in test_urls:
                try:
                    response = client.get(url)
                    if response.status_code < 500:
                        successful_urls += 1
                except Exception:
                    pass

            response_time = (time.time() - start_time) * 1000

            # Check installed apps
            installed_apps = len(settings.INSTALLED_APPS)

            self.results["django"] = {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "successful_urls": f"{successful_urls}/{len(test_urls)}",
                "installed_apps": installed_apps,
                "debug_mode": settings.DEBUG,
                "details": "Django application responding",
            }

        except ImportError as e:
            self.results["django"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Django application health check failed",
            }
            self.overall_status = False

    def check_disk_space(self):
        """Check available disk space"""
        try:
            import shutil
            from django.conf import settings

            # Check main disk usage
            total, used, free = shutil.disk_usage("/")

            # Check logs directory
            logs_path = getattr(settings, "LOGGING_ROOT", "/app/logs")
            logs_used = 0
            if os.path.exists(logs_path):
                try:
                    _, logs_used, _ = shutil.disk_usage(logs_path)
                except OSError:
                    logs_used = 0

            # Check media directory
            media_path = getattr(settings, "MEDIA_ROOT", "/app/media")
            media_used = 0
            if os.path.exists(media_path):
                try:
                    _, media_used, _ = shutil.disk_usage(media_path)
                except OSError:
                    media_used = 0

            free_percentage = (free / total) * 100

            status = (
                "healthy"
                if free_percentage > 10
                else "warning"
                if free_percentage > 5
                else "critical"
            )

            self.results["disk_space"] = {
                "status": status,
                "total_gb": round(total / (1024**3), 2),
                "used_gb": round(used / (1024**3), 2),
                "free_gb": round(free / (1024**3), 2),
                "free_percentage": round(free_percentage, 2),
                "logs_used_mb": round(logs_used / (1024**2), 2),
                "media_used_mb": round(media_used / (1024**2), 2),
                "details": f"Disk usage at {round(100 - free_percentage, 1)}%",
            }

            if status in ["warning", "critical"]:
                self.overall_status = False

        except OSError as e:
            self.results["disk_space"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Disk space check failed",
            }

    def check_memory_usage(self):
        """Check memory usage"""
        try:
            import psutil

            # Get memory info
            memory = psutil.virtual_memory()

            # Get process-specific memory usage
            process = psutil.Process()
            process_memory = process.memory_info()

            memory_percentage = memory.percent
            status = (
                "healthy"
                if memory_percentage < 80
                else "warning"
                if memory_percentage < 90
                else "critical"
            )

            self.results["memory"] = {
                "status": status,
                "total_gb": round(memory.total / (1024**3), 2),
                "available_gb": round(memory.available / (1024**3), 2),
                "used_percentage": round(memory_percentage, 2),
                "process_memory_mb": round(process_memory.rss / (1024**2), 2),
                "details": f"Memory usage at {memory_percentage}%",
            }

            if status in ["warning", "critical"]:
                self.overall_status = False

        except ImportError:
            self.results["memory"] = {
                "status": "info",
                "details": "psutil not available for memory monitoring",
            }
        except OSError as e:
            self.results["memory"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Memory check failed",
            }

    def run_all_checks(self):
        """Run all health checks and return results"""
        print("Running comprehensive health checks...")

        checks = [
            ("Database", self.check_database),
            ("Redis", self.check_redis),
            ("Django App", self.check_django_app),
            ("Disk Space", self.check_disk_space),
            ("Memory Usage", self.check_memory_usage),
            ("Celery", self.check_celery),
        ]

        for check_name, check_func in checks:
            try:
                print(f"Checking {check_name}...")
                check_func()
                service_key = check_name.lower().replace(" ", "_")
                status = self.results.get(service_key, {}).get("status", "unknown")
                print(f"✓ {check_name}: {status}")
            except Exception as e:
                print(f"✗ {check_name}: failed - {str(e)}")
                self.overall_status = False

        # Add timestamp and overall status
        self.results["timestamp"] = time.strftime(
            "%Y-%m-%d %H:%M:%S UTC", time.gmtime()
        )
        self.results["overall_status"] = (
            "healthy" if self.overall_status else "unhealthy"
        )

        return self.results


def main():
    """Command-line interface for health checks"""
    if len(sys.argv) > 1 and sys.argv[1] == "--json":
        # JSON output for monitoring systems
        checker = HealthChecker()
        results = checker.run_all_checks()
        print(json.dumps(results, indent=2))
        sys.exit(0 if results["overall_status"] == "healthy" else 1)
    else:
        # Human-readable output
        checker = HealthChecker()
        results = checker.run_all_checks()

        print("\n" + "=" * 50)
        print("HEALTH CHECK SUMMARY")
        print("=" * 50)

        for service, details in results.items():
            if service in ["timestamp", "overall_status"]:
                continue

            status = details.get("status", "unknown")
            status_symbol = {
                "healthy": "✓",
                "warning": "⚠",
                "critical": "✗",
                "unhealthy": "✗",
                "info": "ℹ",
            }.get(status, "?")

            print(f"{status_symbol} {service.replace('_', ' ').title()}: {status}")
            if "error" in details:
                print(f"   Error: {details['error']}")
            if "details" in details:
                print(f"   Details: {details['details']}")

        print(f"\nOverall Status: {results['overall_status'].upper()}")
        print(f"Timestamp: {results['timestamp']}")

        sys.exit(0 if results["overall_status"] == "healthy" else 1)


if __name__ == "__main__":
    # Setup Django environment
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "scraper.settings")

    try:
        import django

        django.setup()
    except ImportError:
        print("Django not available, some checks will be limited")

    main()
    """Comprehensive health checking for all services"""

    def __init__(self):
        self.results = {}
        self.overall_status = True

    def check_database(self):
        """Check PostgreSQL database connectivity and performance"""
        try:
            start_time = time.time()

            # Test basic connectivity
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()

            # Test transaction capability
            from django.db import transaction

            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT COUNT(*) FROM django_migrations")
                    migrations_count = cursor.fetchone()[0]

            response_time = (time.time() - start_time) * 1000

            self.results["database"] = {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "migrations_count": migrations_count,
                "details": "Database connection and transactions working",
            }

        except Exception as e:
            self.results["database"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Database connectivity failed",
            }
            self.overall_status = False

    def check_redis(self):
        """Check Redis connectivity and performance"""
        try:
            start_time = time.time()

            # Test Django cache
            cache.set("health_check", "test_value", 30)
            cached_value = cache.get("health_check")

            if cached_value != "test_value":
                raise Exception("Cache set/get failed")

            # Test direct Redis connection
            redis_client = redis.Redis.from_url(
                getattr(settings, "REDIS_URL", "redis://localhost:6379/0")
            )
            redis_client.ping()
            redis_info = redis_client.info()

            response_time = (time.time() - start_time) * 1000

            self.results["redis"] = {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "memory_usage": redis_info.get("used_memory_human", "unknown"),
                "connected_clients": redis_info.get("connected_clients", 0),
                "details": "Redis connection and caching working",
            }

        except Exception as e:
            self.results["redis"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Redis connectivity failed",
            }
            self.overall_status = False

    def check_celery(self):
        """Check Celery worker and beat status"""
        try:
            # Initialize Celery app
            celery_app = Celery("scraper")
            celery_app.config_from_object("django.conf:settings", namespace="CELERY")

            # Check active workers
            inspect = celery_app.control.inspect()
            active_workers = inspect.active()

            if not active_workers:
                raise Exception("No active Celery workers found")

            # Check scheduled tasks
            scheduled_tasks = inspect.scheduled()

            # Test task execution
            from scraper.celery_config import test_task

            result = test_task.delay()
            task_result = result.get(timeout=10)

            self.results["celery"] = {
                "status": "healthy",
                "active_workers": len(active_workers) if active_workers else 0,
                "worker_names": list(active_workers.keys()) if active_workers else [],
                "scheduled_tasks_count": sum(
                    len(tasks) for tasks in scheduled_tasks.values()
                )
                if scheduled_tasks
                else 0,
                "test_task_result": task_result,
                "details": "Celery workers and task execution working",
            }

        except Exception as e:
            self.results["celery"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Celery connectivity or task execution failed",
            }
            self.overall_status = False

    def check_django_app(self):
        """Check Django application health"""
        try:
            start_time = time.time()

            # Test URL resolution and view loading
            from django.test import Client

            client = Client()

            # Test main pages
            test_urls = [
                ("/", "home"),
                ("/health/", "health_check"),
            ]

            successful_urls = 0
            for url, name in test_urls:
                try:
                    response = client.get(url)
                    if response.status_code < 500:
                        successful_urls += 1
                except Exception:
                    pass

            response_time = (time.time() - start_time) * 1000

            # Check installed apps
            installed_apps = len(settings.INSTALLED_APPS)

            self.results["django"] = {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "successful_urls": f"{successful_urls}/{len(test_urls)}",
                "installed_apps": installed_apps,
                "debug_mode": settings.DEBUG,
                "details": "Django application responding",
            }

        except Exception as e:
            self.results["django"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Django application health check failed",
            }
            self.overall_status = False

    def check_disk_space(self):
        """Check available disk space"""
        try:
            import shutil

            # Check main disk usage
            total, used, free = shutil.disk_usage("/")

            # Check logs directory
            logs_path = getattr(settings, "LOGGING_ROOT", "/app/logs")
            if os.path.exists(logs_path):
                _, logs_used, _ = shutil.disk_usage(logs_path)
            else:
                logs_used = 0

            # Check media directory
            media_path = settings.MEDIA_ROOT
            if os.path.exists(media_path):
                _, media_used, _ = shutil.disk_usage(media_path)
            else:
                media_used = 0

            free_percentage = (free / total) * 100

            status = (
                "healthy"
                if free_percentage > 10
                else "warning"
                if free_percentage > 5
                else "critical"
            )

            self.results["disk_space"] = {
                "status": status,
                "total_gb": round(total / (1024**3), 2),
                "used_gb": round(used / (1024**3), 2),
                "free_gb": round(free / (1024**3), 2),
                "free_percentage": round(free_percentage, 2),
                "logs_used_mb": round(logs_used / (1024**2), 2),
                "media_used_mb": round(media_used / (1024**2), 2),
                "details": f"Disk usage at {round(100 - free_percentage, 1)}%",
            }

            if status in ["warning", "critical"]:
                self.overall_status = False

        except Exception as e:
            self.results["disk_space"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Disk space check failed",
            }

    def check_memory_usage(self):
        """Check memory usage"""
        try:
            import psutil

            # Get memory info
            memory = psutil.virtual_memory()

            # Get process-specific memory usage
            process = psutil.Process()
            process_memory = process.memory_info()

            memory_percentage = memory.percent
            status = (
                "healthy"
                if memory_percentage < 80
                else "warning"
                if memory_percentage < 90
                else "critical"
            )

            self.results["memory"] = {
                "status": status,
                "total_gb": round(memory.total / (1024**3), 2),
                "available_gb": round(memory.available / (1024**3), 2),
                "used_percentage": round(memory_percentage, 2),
                "process_memory_mb": round(process_memory.rss / (1024**2), 2),
                "details": f"Memory usage at {memory_percentage}%",
            }

            if status in ["warning", "critical"]:
                self.overall_status = False

        except ImportError:
            self.results["memory"] = {
                "status": "info",
                "details": "psutil not available for memory monitoring",
            }
        except Exception as e:
            self.results["memory"] = {
                "status": "unhealthy",
                "error": str(e),
                "details": "Memory check failed",
            }

    def run_all_checks(self):
        """Run all health checks and return results"""
        print("Running comprehensive health checks...")

        checks = [
            ("Database", self.check_database),
            ("Redis", self.check_redis),
            ("Django App", self.check_django_app),
            ("Disk Space", self.check_disk_space),
            ("Memory Usage", self.check_memory_usage),
            ("Celery", self.check_celery),
        ]

        for check_name, check_func in checks:
            try:
                print(f"Checking {check_name}...")
                check_func()
                status = self.results.get(check_name.lower().replace(" ", "_"), {}).get(
                    "status", "unknown"
                )
                print(f"✓ {check_name}: {status}")
            except Exception as e:
                print(f"✗ {check_name}: failed - {str(e)}")
                self.overall_status = False

        # Add timestamp and overall status
        self.results["timestamp"] = time.strftime(
            "%Y-%m-%d %H:%M:%S UTC", time.gmtime()
        )
        self.results["overall_status"] = (
            "healthy" if self.overall_status else "unhealthy"
        )

        return self.results


def main():
    """Command-line interface for health checks"""
    if len(sys.argv) > 1 and sys.argv[1] == "--json":
        # JSON output for monitoring systems
        checker = HealthChecker()
        results = checker.run_all_checks()
        print(json.dumps(results, indent=2))
        sys.exit(0 if results["overall_status"] == "healthy" else 1)
    else:
        # Human-readable output
        checker = HealthChecker()
        results = checker.run_all_checks()

        print("\n" + "=" * 50)
        print("HEALTH CHECK SUMMARY")
        print("=" * 50)

        for service, details in results.items():
            if service in ["timestamp", "overall_status"]:
                continue

            status = details.get("status", "unknown")
            status_symbol = {
                "healthy": "✓",
                "warning": "⚠",
                "critical": "✗",
                "unhealthy": "✗",
                "info": "ℹ",
            }.get(status, "?")

            print(f"{status_symbol} {service.replace('_', ' ').title()}: {status}")
            if "error" in details:
                print(f"   Error: {details['error']}")
            if "details" in details:
                print(f"   Details: {details['details']}")

        print(f"\nOverall Status: {results['overall_status'].upper()}")
        print(f"Timestamp: {results['timestamp']}")

        sys.exit(0 if results["overall_status"] == "healthy" else 1)


if __name__ == "__main__":
    # Setup Django environment
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "scraper.settings")

    import django

    django.setup()

    main()
