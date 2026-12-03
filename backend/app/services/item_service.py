import builtins
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import NamedTuple, Protocol

from app.domain.models.item import (
    Item,
    ItemPartnerLink,
    ItemPrice,
    ItemPriceHistory,
    ScrapingTask,
    article_key,
)
from app.domain.models.partner import Partner
from app.infrastructure.unit_of_work import UnitOfWork
from app.schemas.item import ItemCreate, ItemUpdate
from app.services.errors import ConflictError, NotFoundError
from app.services.scrape_queue import ScrapeQueue


class PricePoint(NamedTuple):
    partner_id: int
    price: Decimal
    is_available: bool
    recorded_at: datetime


class QueuedRun(NamedTuple):
    queued: int
    run_id: str


class ProgressCounter(Protocol):
    def start(self, total: int) -> str: ...


@dataclass(frozen=True)
class PartnerPrice:
    partner: Partner
    link: ItemPartnerLink | None
    price: ItemPrice | None


def dedupe_by_article(items: list[Item]) -> list[Item]:
    """One item per article: prefer the one with prices, then the one with a status."""
    chosen: dict = {}
    for item in items:
        key = article_key(item.article)
        if not key:
            chosen[f"__id_{item.id}"] = item
            continue
        existing = chosen.get(key)
        if existing is None:
            chosen[key] = item
            continue
        has_prices, existing_has_prices = bool(item.prices), bool(existing.prices)
        if (
            has_prices
            and not existing_has_prices
            or has_prices == existing_has_prices
            and item.status
            and not existing.status
        ):
            chosen[key] = item
    return list(chosen.values())


class ItemService:
    def __init__(self, uow: UnitOfWork, queue: ScrapeQueue, progress: ProgressCounter):
        self._uow = uow
        self._queue = queue
        self._progress = progress

    async def get(self, item_id: int) -> Item:
        item = await self._uow.items.get_by_id(item_id)
        if not item:
            raise NotFoundError("Item not found")
        return item

    async def _ensure_article_free(self, article: str | None, item_id: int | None = None):
        if not article_key(article):
            return
        other = await self._uow.items.get_by_article(article)
        if other and other.id != item_id:
            raise ConflictError(f"Item with article {article.strip()} already exists")

    async def create(self, data: ItemCreate) -> Item:
        await self._ensure_article_free(data.article)
        item = self._uow.items.add(Item(**data.model_dump()))
        await self._uow.commit()
        await self._uow.refresh(item)
        return item

    async def update(self, item_id: int, data: ItemUpdate) -> Item:
        item = await self.get(item_id)
        if data.article is not None and article_key(data.article) != article_key(item.article):
            await self._ensure_article_free(data.article, item.id)
        for field, value in data.model_dump(exclude_unset=True).items():
            if value is not None:
                setattr(item, field, value)
        await self._uow.commit()
        await self._uow.refresh(item)
        return item

    async def delete(self, item_id: int) -> None:
        await self._uow.items.remove(await self.get(item_id))
        await self._uow.commit()

    async def list(self, skip: int, limit: int) -> list[Item]:
        return dedupe_by_article(await self._uow.items.list_with_prices_and_links(skip, limit))

    async def search(self, name: str, limit: int) -> builtins.list[Item]:
        return dedupe_by_article(await self._uow.items.search_with_prices_and_links(name, limit))

    async def device_types(self) -> builtins.list[str]:
        return await self._uow.items.device_types()

    async def detail(self, item_id: int) -> tuple[Item, builtins.list[PartnerPrice]]:
        """Linked partners first (with their price, if any), then prices left without a link."""
        item = await self.get(item_id)
        prices = {p.partner_id: p for p in await self._uow.prices.for_item(item_id)}
        links = {link.partner_id: link for link in await self._uow.links.active_for_item(item_id)}
        partners = await self._uow.partners.get_many(set(links) | set(prices))

        result = [
            PartnerPrice(partners[pid], link, prices.get(pid))
            for pid, link in links.items()
            if pid in partners
        ]
        result += [
            PartnerPrice(partners[pid], None, price)
            for pid, price in prices.items()
            if pid not in links and pid in partners
        ]
        return item, result

    async def price_history(
        self, item_id: int, days: int
    ) -> builtins.list[tuple[ItemPriceHistory | PricePoint, str]]:
        await self.get(item_id)
        since = datetime.now(UTC) - timedelta(days=days)
        opening = [
            (PricePoint(r.partner_id, r.price, r.is_available, since), name)
            for r, name in await self._uow.item_history.latest_before(item_id, since)
        ]
        return opening + await self._uow.item_history.since(item_id, since)

    async def price_insights(self, item_id: int) -> builtins.list[dict]:
        await self.get(item_id)
        now = datetime.now(UTC)
        min_30 = await self._uow.item_history.min_per_partner(item_id, now - timedelta(days=30))
        avg_90 = await self._uow.item_history.avg_per_partner(item_id, now - timedelta(days=90))
        prices = await self._uow.prices.for_item(item_id)
        current = {p.partner_id: float(p.price) for p in prices}
        names = {p.partner_id: p.partner.name for p in prices if p.partner}

        insights = []
        for pid in set(min_30) | set(avg_90) | set(current):
            name = (
                names.get(pid)
                or min_30.get(pid, (None,))[0]
                or avg_90.get(pid, (None,))[0]
                or str(pid)
            )
            low = min_30.get(pid, (None, None))[1]
            avg = avg_90.get(pid, (None, None))[1]
            price = current.get(pid)
            insights.append(
                {
                    "partner_id": pid,
                    "partner_name": name,
                    "min_30d": low,
                    "avg_90d": round(avg, 2) if avg else None,
                    "current_price": price,
                    "below_avg_90d": price is not None and avg is not None and price < avg,
                }
            )
        return insights

    async def dumping(self) -> list:
        return await self._uow.prices.dumping()

    async def delete_price(self, item_id: int, partner_id: int) -> None:
        price = await self._uow.prices.get_by_item_and_partner(item_id, partner_id)
        if not price:
            raise NotFoundError("Price not found")
        await self._uow.prices.remove(price)
        await self._uow.commit()

    async def _queue_links(
        self,
        link_ids: builtins.list[int],
        name: str,
        url: str,
        user_id: int,
        run_id: str | None = None,
    ) -> int:
        for link_id in link_ids:
            self._queue.link(link_id, run_id)
        self._uow.tasks.add(
            ScrapingTask(
                name=name,
                url=url,
                status="completed",
                created_by_id=user_id,
                items_found=len(link_ids),
                completed_at=datetime.now(UTC),
            )
        )
        await self._uow.commit()
        return len(link_ids)

    async def queue_all(self, user_id: int) -> QueuedRun:
        link_ids = await self._uow.links.active_ids()
        run_id = self._progress.start(len(link_ids))
        name = "Оновити всі ціни партнерів"
        queued = await self._queue_links(link_ids, name, "all-links", user_id, run_id)
        return QueuedRun(queued, run_id)

    async def queue_items(self, item_ids: builtins.list[int], user_id: int) -> QueuedRun:
        link_ids = await self._uow.links.active_ids(item_ids)
        run_id = self._progress.start(len(link_ids))
        name = f"Bulk: оновити ціни {len(item_ids)} товарів"
        queued = await self._queue_links(link_ids, name, "bulk-scrape", user_id, run_id)
        return QueuedRun(queued, run_id)

    async def queue_item(self, item_id: int, user_id: int) -> int:
        item = await self.get(item_id)
        link_ids = [link.id for link in await self._uow.links.active_for_item(item_id)]
        if not link_ids:
            return 0
        name = f"Оновити ціни: {item.name}"
        return await self._queue_links(link_ids, name, f"item/{item_id}", user_id)
