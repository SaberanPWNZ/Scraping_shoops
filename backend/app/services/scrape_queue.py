from typing import Protocol


class ScrapeQueue(Protocol):
    def link(self, link_id: int, run_id: str | None = None, countdown: float = 0) -> None: ...

    def product_url(
        self, product_url_id: int, run_id: str | None = None, countdown: float = 0
    ) -> None: ...

    def refresh_all(self, task_id: int) -> None: ...
