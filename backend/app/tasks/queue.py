from typing import Optional

from app.tasks.worker import refresh_all_tracked_urls, scrape_item_link, scrape_product_url


class CeleryScrapeQueue:
    def link(self, link_id: int, run_id: Optional[str] = None) -> None:
        scrape_item_link.delay(link_id, run_id=run_id)

    def product_url(self, product_url_id: int) -> None:
        scrape_product_url.delay(product_url_id)

    def refresh_all(self, task_id: int) -> None:
        refresh_all_tracked_urls.delay(task_id=task_id)
