import copy
from unittest.mock import AsyncMock, MagicMock

REPOS = (
    "items",
    "prices",
    "links",
    "partners",
    "partner_domains",
    "tasks",
    "item_history",
    "users",
    "webhooks",
    "audit_logs",
    "blocked_ips",
    "catalog_sources",
    "scrape_samples",
    "evidence",
    "subscriptions",
)

_DEFAULTS = {
    "items": {"get_by_article": None, "by_articles": {}},
    "partners": {"get_by_slug": None},
    "links": {
        "find": None,
        "find_by_article": None,
        "get_by_item_and_partner": [],
        "parser_health": (0, 0),
    },
    "prices": {"get_by_item_and_partner": None, "with_rrp_by_shop": []},
    "blocked_ips": {"get_by_ip": None},
    "item_history": {"last_recorded_at": None},
    "partner_domains": {"owner_of": None, "list_for_partner": []},
    "catalog_sources": {"list_ordered": [], "items_of": [], "ever_created": False},
    "scrape_samples": {"latest_at": None, "list_recent": []},
    "evidence": {"latest_price": None, "for_partner": []},
    "subscriptions": {"find": None, "for_user": [], "recipients": []},
}


class FakeUow:
    def __init__(self):
        self.session = MagicMock()
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()
        self.refresh = AsyncMock()
        self.advisory_lock = AsyncMock()
        for name in REPOS:
            repo = AsyncMock()
            repo.add = MagicMock(side_effect=lambda obj: obj)
            repo.get_by_id = AsyncMock(return_value=None)
            for method, value in _DEFAULTS.get(name, {}).items():
                setattr(repo, method, AsyncMock(return_value=copy.copy(value)))
            setattr(self, name, repo)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def factory(self):
        return lambda: self


class FakeScraper:
    def __init__(self, result=None, failure=None, error=None):
        self._result = result
        self._error = error
        self.last_failure = failure
        self.last_page = None
        self.urls = []

    async def scrape(self, url):
        self.urls.append(url)
        if self._error:
            raise self._error
        return self._result
