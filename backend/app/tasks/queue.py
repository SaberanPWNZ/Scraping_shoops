from app.tasks.worker import scrape_item_link


class CeleryScrapeQueue:
    def link(self, link_id: int) -> None:
        scrape_item_link.delay(link_id)
