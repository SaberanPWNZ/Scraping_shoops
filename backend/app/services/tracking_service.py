from dataclasses import dataclass
from datetime import UTC, datetime

from app.domain.models.item import Item
from app.domain.models.partner import (
    ProductData,
    ProductURL,
    URLMatch,
)
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import (
    AlreadyExistsError,
    ConflictError,
    NotFoundError,
    UnprocessableError,
)
from app.services.partner_domain_service import PartnerDomainService
from app.services.scrape_queue import ScrapeQueue


@dataclass(frozen=True)
class TrackedUrl:
    url: ProductURL
    data: ProductData | None
    item: Item | None


def article_from_url(url: str) -> str:
    """Last non-empty path segment: the fallback article when the page has none."""
    segments = url.rstrip("/").split("/")
    return next((seg for seg in reversed(segments) if seg), "unknown")[:50]


class TrackingService:
    def __init__(
        self, uow: UnitOfWork, queue: ScrapeQueue, domains: PartnerDomainService | None = None
    ):
        self._uow = uow
        self._queue = queue
        self._domains = domains or PartnerDomainService(uow)

    async def list(self, user_id: int) -> list[TrackedUrl]:
        rows = await self._uow.product_urls.list_for_user_with_details(user_id)
        return [TrackedUrl(*row) for row in rows]

    async def _own_url(self, user_id: int, url_id: int) -> ProductURL:
        url_obj = await self._uow.product_urls.get_by_id(url_id)
        if not url_obj or url_obj.user_id != user_id:
            raise NotFoundError("URL not found")
        return url_obj

    async def _tracked(self, url_obj: ProductURL) -> TrackedUrl:
        data = await self._uow.product_data.get_by_url(url_obj.id)
        item = None
        if data:
            confirmed = await self._uow.url_matches.confirmed(data.id)
            if confirmed:
                item = await self._uow.items.get_by_id(confirmed[0].item_id)
        return TrackedUrl(url_obj, data, item)

    async def add(self, user_id: int, url: str) -> TrackedUrl:
        if await self._uow.product_urls.find_for_user(user_id, url):
            raise AlreadyExistsError("URL is already being tracked")
        _, partner = await self._domains.resolve(url)
        url_obj = self._uow.product_urls.add(
            ProductURL(url=url, partner=partner.slug if partner else "unknown", user_id=user_id)
        )
        await self._uow.commit()
        await self._uow.refresh(url_obj)
        self._queue.product_url(url_obj.id)
        return TrackedUrl(url_obj, None, None)

    async def remove(self, user_id: int, url_id: int) -> None:
        await self._uow.product_urls.remove(await self._own_url(user_id, url_id))
        await self._uow.commit()

    async def refresh(self, user_id: int, url_id: int) -> TrackedUrl:
        url_obj = await self._own_url(user_id, url_id)
        url_obj.is_processed = False
        await self._uow.commit()
        self._queue.product_url(url_id)
        return await self._tracked(url_obj)

    async def unlink(self, user_id: int, url_id: int) -> TrackedUrl:
        url_obj = await self._own_url(user_id, url_id)
        data = await self._uow.product_data.get_by_url(url_id)
        if data:
            for match in await self._uow.url_matches.confirmed(data.id):
                match.is_confirmed = False
        for link in await self._uow.links.with_url(url_obj.url):
            link.is_active = False
        await self._uow.commit()
        return await self._tracked(url_obj)

    async def link(self, user_id: int, url_id: int, item_id: int) -> TrackedUrl:
        url_obj = await self._own_url(user_id, url_id)
        if not url_obj.is_processed:
            raise ConflictError("URL has not been scraped yet")
        data = await self._uow.product_data.get_by_url(url_id)
        if not data:
            raise ConflictError("No scraped data available")
        item = await self._uow.items.get_by_id(item_id)
        if not item:
            raise NotFoundError("Item not found")

        _, partner = await self._domains.resolve(url_obj.url)
        if not partner:
            raise UnprocessableError(
                "Магазин для цього посилання не знайдено. Додайте домен у налаштуваннях магазину"
            )
        await self._domains.ensure_link_allowed(partner, url_obj.url)
        article = data.article or article_from_url(url_obj.url)
        link_id = await self._uow.links.upsert_active(item_id, partner.id, article, url_obj.url)
        if data.price is not None:
            is_available = data.availability == "in_stock"
            await self._uow.prices.upsert(item_id, partner.id, data.price, is_available)
        await self._confirm_match(data.id, item, user_id)
        await self._uow.commit()

        self._queue.link(link_id)
        return await self._tracked(url_obj)

    async def _confirm_match(self, product_data_id: int, item: Item, user_id: int) -> None:
        now = datetime.now(UTC)
        match = await self._uow.url_matches.find(product_data_id, item.id)
        if not match:
            self._uow.url_matches.add(
                URLMatch(
                    product_data_id=product_data_id,
                    item_id=item.id,
                    item_name=item.name,
                    confidence_level="manual",
                    confidence_score=1.0,
                    match_reasons=["manual"],
                    is_confirmed=True,
                    confirmed_by_id=user_id,
                    confirmed_at=now,
                )
            )
            return
        match.is_confirmed = True
        match.confidence_level = "manual"
        match.confidence_score = 1.0
        match.confirmed_by_id = user_id
        match.confirmed_at = now
