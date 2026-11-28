from app.tasks.celery_app import celery_app

SCRAPE_ITEM_LINK = "app.tasks.worker.scrape_item_link"
SCRAPE_PRODUCT_URL = "app.tasks.worker.scrape_product_url"
REFRESH_ALL = "app.tasks.worker.refresh_all_tracked_urls"


class CeleryScrapeQueue:
    def link(self, link_id: int, run_id: str | None = None, countdown: float = 0) -> None:
        celery_app.send_task(
            SCRAPE_ITEM_LINK, args=[link_id], kwargs={"run_id": run_id}, countdown=countdown
        )

    def product_url(
        self, product_url_id: int, run_id: str | None = None, countdown: float = 0
    ) -> None:
        celery_app.send_task(
            SCRAPE_PRODUCT_URL,
            args=[product_url_id],
            kwargs={"run_id": run_id},
            countdown=countdown,
        )

    def refresh_all(self, task_id: int) -> None:
        celery_app.send_task(REFRESH_ALL, kwargs={"task_id": task_id})
