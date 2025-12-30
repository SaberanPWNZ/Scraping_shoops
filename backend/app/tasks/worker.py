from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "scraping_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "stores.Auchan.tasks",
        "stores.Brain.tasks",
        "stores.CAN.tasks",
        "stores.Citrus.tasks",
        "stores.Click.tasks",
        "stores.Comfy.tasks",
        "stores.Comtrading.tasks",
        "stores.EXE.tasks",
        "stores.F.tasks",
        "stores.Foxtrot.tasks",
        "stores.Itbox.tasks",
        "stores.KTC.tasks",
        "stores.Moyo.tasks",
        "stores.MTA.tasks",
        "stores.Portativ.tasks",
        "stores.Rozetka.tasks",
        "stores.Setevuha.tasks",
        "stores.WO.tasks",
        "stores.WacomStore.tasks",
        "stores.Telemart.tasks",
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
        "schedule": 3600 * 8,
    },
    "scrape-all-partners-evening": {
        "task": "app.tasks.worker.scrape_all_partners",
        "schedule": 3600 * 20,
    },
}
