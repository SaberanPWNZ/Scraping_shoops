from typing import Optional, Protocol


class ScrapeQueue(Protocol):
    def link(self, link_id: int, run_id: Optional[str] = None) -> None:
        ...

    def product_url(self, product_url_id: int) -> None:
        ...

    def refresh_all(self, task_id: int) -> None:
        ...
