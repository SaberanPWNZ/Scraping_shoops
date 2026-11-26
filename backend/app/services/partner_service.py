import re
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Protocol, Tuple

from app.core.config import settings
from app.domain.models.item import Item, ItemPartnerLink, ItemPrice, ScrapingTask
from app.domain.models.partner import Partner
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import ConflictError, NotFoundError

LinkRow = Tuple[ItemPartnerLink, Item, Optional[ItemPrice]]


class ScrapeQueue(Protocol):
    def link(self, link_id: int) -> None:
        ...


def slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    return re.sub(r"[\s_-]+", "-", slug)


class PartnerService:
    def __init__(self, uow: UnitOfWork, queue: ScrapeQueue):
        self._uow = uow
        self._queue = queue

    async def list(self) -> List[Partner]:
        return await self._uow.partners.list_by_name()

    async def get(self, partner_id: int) -> Partner:
        partner = await self._uow.partners.get_by_id(partner_id)
        if not partner:
            raise NotFoundError("Partner not found")
        return partner

    async def get_by_slug(self, slug: str) -> Partner:
        partner = await self._uow.partners.get_by_slug(slug)
        if not partner:
            raise NotFoundError("Partner not found")
        return partner

    async def detail(self, slug: str) -> Tuple[Partner, List[LinkRow]]:
        partner = await self.get_by_slug(slug)
        return partner, await self._uow.links.active_for_partner(partner.id)

    async def create(self, name: str, web_site: Optional[str]) -> Partner:
        slug = slugify(name)
        if await self._uow.partners.get_by_slug(slug):
            raise ConflictError("Partner with this name already exists")
        partner = self._uow.partners.add(Partner(name=name, web_site=web_site, slug=slug))
        await self._uow.commit()
        await self._uow.refresh(partner)
        return partner

    async def update(self, partner_id: int, changes: dict) -> Partner:
        partner = await self.get(partner_id)
        if changes.get("name") is not None:
            partner.name = changes["name"]
            partner.slug = slugify(changes["name"])
        if changes.get("web_site") is not None:
            partner.web_site = changes["web_site"]
        if changes.get("is_active") is not None:
            partner.is_active = changes["is_active"]
        if changes.get("logo_url") is not None:
            partner.logo = changes["logo_url"][:500] or None
        await self._uow.commit()
        await self._uow.refresh(partner)
        return partner

    async def delete(self, partner_id: int) -> None:
        await self._uow.partners.remove(await self.get(partner_id))
        await self._uow.commit()

    async def create_link(
        self, partner_id: int, item_id: int, url: str, article: Optional[str]
    ) -> ItemPartnerLink:
        await self.get(partner_id)
        item = await self._uow.items.get_by_id(item_id)
        if not item:
            raise NotFoundError("Item not found")
        if await self._uow.links.find(item_id, partner_id, url):
            raise ConflictError("Link already exists")

        link = self._uow.links.add(
            ItemPartnerLink(
                item_id=item_id,
                partner_id=partner_id,
                partner_url=url,
                partner_article=article or item.article,
            )
        )
        await self._uow.commit()
        await self._uow.refresh(link)
        self._queue.link(link.id)
        return link

    async def _get_link(self, link_id: int) -> ItemPartnerLink:
        link = await self._uow.links.get_by_id(link_id)
        if not link:
            raise NotFoundError("Link not found")
        return link

    async def update_link(
        self, link_id: int, url: Optional[str], article: Optional[str]
    ) -> ItemPartnerLink:
        link = await self._get_link(link_id)
        url_changed = url is not None and url != link.partner_url
        if url is not None:
            link.partner_url = url
        if article is not None:
            link.partner_article = article
        await self._uow.commit()
        await self._uow.refresh(link)
        if url_changed and link.is_active:
            self._queue.link(link.id)
        return link

    async def delete_link(self, link_id: int) -> None:
        link = await self._get_link(link_id)
        price = await self._uow.prices.get_by_item_and_partner(link.item_id, link.partner_id)
        if price:
            await self._uow.prices.remove(price)
        await self._uow.links.remove(link)
        await self._uow.commit()

    async def problem_links(self) -> List[Tuple[ItemPartnerLink, Item, Partner]]:
        stale_before = datetime.now(timezone.utc) - timedelta(hours=settings.LINK_STALE_HOURS)
        return await self._uow.links.problems(stale_before)

    async def queue_scrape(self, partner_id: int, user_id: int) -> int:
        partner = await self.get(partner_id)
        link_ids = await self._uow.links.active_ids_for_partner(partner_id)
        for link_id in link_ids:
            self._queue.link(link_id)
        self._uow.tasks.add(
            ScrapingTask(
                name=f"Оновити ціни партнера: {partner.name}",
                url=f"partner/{partner_id}",
                status="completed",
                created_by_id=user_id,
                items_found=len(link_ids),
                completed_at=datetime.now(timezone.utc),
            )
        )
        await self._uow.commit()
        return len(link_ids)
