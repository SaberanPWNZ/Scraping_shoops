from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "scraping_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.worker"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone=settings.TIMEZONE,
    enable_utc=True,
    task_track_started=True,
    task_time_limit=600,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    worker_max_memory_per_child=512000,
    result_expires=3600,
)

celery_app.conf.beat_schedule = {
    "refresh-all-tracked-urls": {
        "task": "app.tasks.worker.refresh_all_tracked_urls",
        "schedule": crontab(minute=0),
    },
    "sync-catalog-sources": {
        "task": "app.tasks.worker.sync_catalog_sources",
        "schedule": crontab(minute="*/10"),
    },
    "send-dumping-report": {
        "task": "app.tasks.worker.send_dumping_report",
        "schedule": crontab(hour=9, minute=0),
    },
    "send-shop-health-report": {
        "task": "app.tasks.worker.send_shop_health_report",
        "schedule": crontab(hour=8, minute=30),
    },
    "purge-price-history": {
        "task": "app.tasks.worker.purge_price_history",
        "schedule": crontab(hour=3, minute=30),
    },
    "purge-audit-log": {
        "task": "app.tasks.worker.purge_audit_log",
        "schedule": crontab(hour=3, minute=45),
    },
    "close-stale-tasks": {
        "task": "app.tasks.worker.close_stale_tasks",
        "schedule": crontab(minute="*/15"),
    },
}

if 0 < settings.TELEGRAM_DIGEST_MINUTES < 60:
    _digest_schedule = crontab(minute=f"*/{settings.TELEGRAM_DIGEST_MINUTES}")
else:
    _digest_schedule = crontab(minute=0)
if settings.TELEGRAM_DIGEST_MINUTES:
    celery_app.conf.beat_schedule["send-channel-digest"] = {
        "task": "app.tasks.worker.send_channel_digest",
        "schedule": _digest_schedule,
    }

if settings.RRP_WEEKLY_REPORT_DAY:
    celery_app.conf.beat_schedule["send-weekly-rrp-report"] = {
        "task": "app.tasks.worker.send_weekly_rrp_report",
        "schedule": crontab(
            day_of_week=settings.RRP_WEEKLY_REPORT_DAY,
            hour=settings.RRP_WEEKLY_REPORT_HOUR,
            minute=0,
        ),
    }

BEAT_LABELS = {
    "send-weekly-rrp-report": "Щотижневий звіт порушень РРЦ",
    "send-channel-digest": "Дайджест змін цін у Telegram-групу та особисті підписки",
    "refresh-all-tracked-urls": "Оновлення цін партнерів",
    "sync-catalog-sources": "Синхронізація каталогу",
    "send-dumping-report": "Звіт демпінг",
    "send-shop-health-report": "Звіт про стан парсингу магазинів",
    "purge-price-history": "Очищення старої історії цін",
    "purge-audit-log": "Очищення старого журналу дій",
    "close-stale-tasks": "Закриття завислих задач",
}
