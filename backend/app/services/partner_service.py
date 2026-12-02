import builtins
import re
from datetime import UTC, datetime, timedelta

from app.core.config import settings
from app.domain.models.item import Item, ItemPartnerLink, ItemPrice, ScrapingTask
from app.domain.models.partner import Partner
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import ConflictError, NotFoundError
from app.services.partner_domain_service import PartnerDomainService
from app.services.scrape_queue import ScrapeQueue

LinkRow = tuple[ItemPartnerLink, Item, ItemPrice | None]


def slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    return re.sub(r"[\s_-]+", "-", slug)


class PartnerService:
    def __init__(
        self, uow: UnitOfWork, queue: ScrapeQueue, domains: PartnerDomainService | None = None
    ):
        self._uow = uow
        self._queue = queue
        self._domains = domains or PartnerDomainService(uow)

    async def list(self) -> list[Partner]:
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

    async def detail(self, slug: str) -> tuple[Partner, builtins.list[LinkRow]]:
        partner = await self.get_by_slug(slug)
        return partner, await self._uow.links.active_for_partner(partner.id)

    async def create(self, name: str, web_site: str | None) -> Partner:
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
            slug = slugify(changes["name"])
            taken = await self._uow.partners.get_by_slug(slug)
            if taken and taken.id != partner.id:
                raise ConflictError("Partner with this name already exists")
            partner.name = changes["name"]
            partner.slug = slug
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
        self, partner_id: int, item_id: int, url: str, article: str | None
    ) -> ItemPartnerLink:
        partner = await self.get(partner_id)
        item = await self._uow.items.get_by_id(item_id)
        if not item:
            raise NotFoundError("Item not found")
        if await self._uow.links.find(item_id, partner_id, url):
            raise ConflictError("Link already exists")
        await self._domains.ensure_link_allowed(partner, url)
        article = article or item.article
        await self._ensure_article_free(item_id, partner_id, article)

        link = self._uow.links.add(
            ItemPartnerLink(
                item_id=item_id,
                partner_id=partner_id,
                partner_url=url,
                partner_article=article,
            )
        )
        await self._uow.commit()
        await self._uow.refresh(link)
        self._queue.link(link.id)
        return link

    async def _ensure_article_free(
        self, item_id: int, partner_id: int, article: str | None, link_id: int | None = None
    ) -> None:
        if not article:
            return
        other = await self._uow.links.find_by_article(item_id, partner_id, article)
        if other and other.id != link_id:
            raise ConflictError("This item already has a link with this article for the partner")

    async def _get_link(self, link_id: int) -> ItemPartnerLink:
        link = await self._uow.links.get_by_id(link_id)
        if not link:
            raise NotFoundError("Link not found")
        return link

    async def update_link(
        self, link_id: int, url: str | None, article: str | None
    ) -> ItemPartnerLink:
        link = await self._get_link(link_id)
        url_changed = url is not None and url != link.partner_url
        if url_changed:
            other = await self._uow.links.find(link.item_id, link.partner_id, url)
            if other and other.id != link.id:
                raise ConflictError("Link already exists")
            await self._domains.ensure_link_allowed(await self.get(link.partner_id), url)
            link.partner_url = url
        if article is not None and article != link.partner_article:
            await self._ensure_article_free(link.item_id, link.partner_id, article, link.id)
            link.partner_article = article
        await self._uow.commit()
        await self._uow.refresh(link)
        if url_changed and link.is_active:
            self._queue.link(link.id)
        return link

    async def delete_link(self, link_id: int) -> None:
        link = await self._get_link(link_id)
        siblings = await self._uow.links.get_by_item_and_partner(link.item_id, link.partner_id)
        if all(other.id == link.id for other in siblings):
            price = await self._uow.prices.get_by_item_and_partner(link.item_id, link.partner_id)
            if price:
                await self._uow.prices.remove(price)
        await self._uow.links.remove(link)
        await self._uow.commit()

    async def problem_links(self) -> builtins.list[tuple[ItemPartnerLink, Item, Partner]]:
        stale_before = datetime.now(UTC) - timedelta(hours=settings.LINK_STALE_HOURS)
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
                completed_at=datetime.now(UTC),
            )
        )
        await self._uow.commit()
        return len(link_ids)
