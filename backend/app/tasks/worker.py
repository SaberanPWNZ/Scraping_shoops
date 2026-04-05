from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "scraping_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "stores.auchan.tasks",
        "stores.brain.tasks",
        "stores.can.tasks",
        "stores.citrus.tasks",
        "stores.click.tasks",
        "stores.comfy.tasks",
        "stores.comtrading.tasks",
        "stores.exe.tasks",
        "stores.fotos.tasks",
        "stores.foxtrot.tasks",
        "stores.itbox.tasks",
        "stores.ktc.tasks",
        "stores.moyo.tasks",
        "stores.mta.tasks",
        "stores.portativ.tasks",
        "stores.rozetka.tasks",
        "stores.setevuha.tasks",
        "stores.wo.tasks",
        "stores.wacom_store.tasks",
        "stores.telemart.tasks",
    ]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Europe/Kiev",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=600,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
)

celery_app.conf.beat_schedule = {
    "scrape-all-partners-morning": {
        "task": "app.tasks.worker.scrape_all_partners",
        "schedule": crontab(hour=8, minute=0),
    },
    "scrape-all-partners-evening": {
        "task": "app.tasks.worker.scrape_all_partners",
        "schedule": crontab(hour=20, minute=0),
    },
}
