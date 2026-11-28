from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, Tuple

from sqlalchemy import String, and_, case, cast, distinct, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.models.item import (
    Item,
    ItemPartnerLink,
    ItemPrice,
    ItemPriceHistory,
    ScrapingTask,
    article_key,
    article_key_sql,
)
from app.domain.models.partner import Partner
from app.infrastructure.repositories.base import BaseRepository


class ItemRepository(BaseRepository[Item]):
    def __init__(self, db: AsyncSession):
        super().__init__(Item, db)

    async def get_by_article(self, article: str) -> Optional[Item]:
        result = await self.db.execute(
            select(Item).where(article_key_sql(Item.article) == article_key(article)).limit(1)
        )
        return result.scalar_one_or_none()

    async def by_articles(self, articles) -> dict:
        """{article_key: item}, matched case- and whitespace-insensitively."""
        keys = {article_key(a) for a in articles} - {""}
        if not keys:
            return {}
        result = await self.db.execute(
            select(Item).where(article_key_sql(Item.article).in_(sorted(keys)))
        )
        return {article_key(item.article): item for item in result.scalars().all()}

    async def get_with_prices(self, item_id: int) -> Optional[Item]:
        result = await self.db.execute(
            select(Item).options(selectinload(Item.prices)).where(Item.id == item_id)
        )
        return result.scalar_one_or_none()

    async def search_by_name(self, name: str, limit: int = 10) -> List[Item]:
        result = await self.db.execute(
            select(Item)
            .where(or_(Item.name.ilike(f"%{name}%"), Item.article.ilike(f"%{name}%")))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_with_prices_and_links(self, skip: int, limit: int) -> List[Item]:
        result = await self.db.execute(
            select(Item)
            .options(selectinload(Item.prices), selectinload(Item.partner_links))
            .order_by(Item.name)
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def search_with_prices_and_links(self, name: str, limit: int) -> List[Item]:
        result = await self.db.execute(
            select(Item)
            .options(selectinload(Item.prices), selectinload(Item.partner_links))
            .where(or_(Item.name.ilike(f"%{name}%"), Item.article.ilike(f"%{name}%")))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_unique_articles(self) -> int:
        """Items counted once per article (case and spaces ignored); no article counts by id."""
        key = case(
            (func.trim(func.coalesce(Item.article, "")) == "", cast(Item.id, String)),
            else_=func.upper(func.trim(Item.article)),
        )
        result = await self.db.execute(select(func.count(distinct(key))))
        return result.scalar_one()

    async def count_available(self) -> int:
        result = await self.db.execute(
            select(func.count(Item.id.distinct()))
            .select_from(Item)
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .where(ItemPrice.is_available.is_(True))
        )
        return result.scalar_one()

    async def device_types(self) -> List[str]:
        result = await self.db.execute(
            select(distinct(Item.device_type))
            .where(Item.device_type.isnot(None))
            .order_by(Item.device_type)
        )
        return [row[0] for row in result.all()]


class ItemPriceRepository(BaseRepository[ItemPrice]):
    def __init__(self, db: AsyncSession):
        super().__init__(ItemPrice, db)

    async def get_by_item_and_partner(self, item_id: int, partner_id: int) -> Optional[ItemPrice]:
        result = await self.db.execute(
            select(ItemPrice).where(
                ItemPrice.item_id == item_id, ItemPrice.partner_id == partner_id
            )
        )
        return result.scalar_one_or_none()

    async def for_item(self, item_id: int) -> List[ItemPrice]:
        result = await self.db.execute(select(ItemPrice).where(ItemPrice.item_id == item_id))
        return list(result.scalars().all())

    def _rrp_comparison(self, condition, by_article: bool):
        order = (Item.article, Partner.name) if by_article else (Partner.name, Item.article)
        return (
            select(
                Item.id.label("item_id"),
                Item.article,
                Item.name,
                Item.brand,
                Item.rrp_price,
                ItemPrice.price,
                ItemPrice.is_available,
                Partner.id.label("partner_id"),
                Partner.name.label("partner_name"),
            )
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(Item.rrp_price.isnot(None), ItemPrice.is_available.is_(True), condition)
            .order_by(*order)
        )

    async def with_rrp_by_shop(self) -> list:
        result = await self.db.execute(
            select(Partner.name, ItemPrice.price, ItemPrice.is_available, Item.rrp_price)
            .join(Item, Item.id == ItemPrice.item_id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(ItemPrice.price > 0)
        )
        return [tuple(row) for row in result.all()]

    async def dumping(self, by_article: bool = False) -> list:
        query = self._rrp_comparison(ItemPrice.price < Item.rrp_price, by_article)
        return list((await self.db.execute(query)).all())

    async def above_rrp(self, by_article: bool = False) -> list:
        query = self._rrp_comparison(ItemPrice.price > Item.rrp_price, by_article)
        return list((await self.db.execute(query)).all())

    async def count_dumping(self) -> int:
        result = await self.db.execute(
            select(func.count())
            .select_from(ItemPrice)
            .join(Item, Item.id == ItemPrice.item_id)
            .where(
                ItemPrice.price < Item.rrp_price,
                ItemPrice.is_available.is_(True),
                Item.rrp_price.isnot(None),
            )
        )
        return result.scalar_one()

    async def availability_mismatches(self, by_article: bool = False) -> list:
        order = (Item.article, Partner.name) if by_article else (Partner.name, Item.article)
        result = await self.db.execute(
            select(Item.article, Item.name, Item.status, Partner.name.label("partner_name"))
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(
                ItemPrice.is_available.is_(True),
                Item.status.notin_(["у наявності"]),
                Item.status.isnot(None),
            )
            .order_by(*order)
        )
        return list(result.all())

    async def check_bounds(self) -> Tuple[Optional[datetime], Optional[datetime]]:
        result = await self.db.execute(
            select(func.max(ItemPrice.last_checked), func.min(ItemPrice.last_checked))
        )
        latest, oldest = result.one()
        return latest, oldest

    async def checked_at(self, checked: datetime) -> Optional[Tuple[ItemPrice, str, str]]:
        result = await self.db.execute(
            select(ItemPrice, Item.name, Partner.name)
            .join(Item, Item.id == ItemPrice.item_id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(ItemPrice.last_checked == checked)
            .limit(1)
        )
        row = result.first()
        return tuple(row) if row else None

    async def upsert(
        self, item_id: int, partner_id: int, price: Optional[Decimal], is_available: bool
    ) -> None:
        """Atomic so concurrent workers never collide on the first price; None keeps the price."""
        now = datetime.now(timezone.utc)
        changes = {"is_available": is_available, "last_checked": now}
        if price is not None:
            changes["price"] = price
        await self.db.execute(
            pg_insert(ItemPrice)
            .values(
                item_id=item_id,
                partner_id=partner_id,
                price=price if price is not None else Decimal("0"),
                is_available=is_available,
                last_checked=now,
            )
            .on_conflict_do_update(index_elements=["item_id", "partner_id"], set_=changes)
        )


class ItemPriceHistoryRepository(BaseRepository[ItemPriceHistory]):
    def __init__(self, db: AsyncSession):
        super().__init__(ItemPriceHistory, db)

    async def since(self, item_id: int, since: datetime) -> List[Tuple[ItemPriceHistory, str]]:
        result = await self.db.execute(
            select(ItemPriceHistory, Partner.name)
            .join(Partner, ItemPriceHistory.partner_id == Partner.id)
            .where(ItemPriceHistory.item_id == item_id, ItemPriceHistory.recorded_at >= since)
            .order_by(ItemPriceHistory.recorded_at)
        )
        return [tuple(row) for row in result.all()]

    async def per_partner(self, item_id: int, since: datetime, aggregate) -> dict:
        result = await self.db.execute(
            select(ItemPriceHistory.partner_id, Partner.name, aggregate(ItemPriceHistory.price))
            .join(Partner, ItemPriceHistory.partner_id == Partner.id)
            .where(ItemPriceHistory.item_id == item_id, ItemPriceHistory.recorded_at >= since)
            .group_by(ItemPriceHistory.partner_id, Partner.name)
        )
        return {pid: (name, float(value)) for pid, name, value in result.all()}

    async def min_per_partner(self, item_id: int, since: datetime) -> dict:
        return await self.per_partner(item_id, since, func.min)

    async def avg_per_partner(self, item_id: int, since: datetime) -> dict:
        return await self.per_partner(item_id, since, func.avg)


class ItemPartnerLinkRepository(BaseRepository[ItemPartnerLink]):
    def __init__(self, db: AsyncSession):
        super().__init__(ItemPartnerLink, db)

    async def get_by_item_and_partner(self, item_id: int, partner_id: int) -> List[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
            )
        )
        return list(result.scalars().all())

    async def find(self, item_id: int, partner_id: int, url: str) -> Optional[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink)
            .where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.partner_url == url,
            )
            .order_by(ItemPartnerLink.id)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def find_by_article(
        self, item_id: int, partner_id: int, article: str
    ) -> Optional[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.partner_article == article,
            )
        )
        return result.scalar_one_or_none()

    async def active_ids(self, item_ids: Optional[List[int]] = None) -> List[int]:
        query = select(ItemPartnerLink.id).where(ItemPartnerLink.is_active.is_(True))
        if item_ids is not None:
            query = query.where(ItemPartnerLink.item_id.in_(item_ids))
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def count_active(self) -> int:
        result = await self.db.execute(
            select(func.count(ItemPartnerLink.id)).where(ItemPartnerLink.is_active.is_(True))
        )
        return result.scalar() or 0

    async def active_ids_and_urls(self) -> List[Tuple[int, str]]:
        result = await self.db.execute(
            select(ItemPartnerLink.id, ItemPartnerLink.partner_url).where(
                ItemPartnerLink.is_active.is_(True)
            )
        )
        return [tuple(row) for row in result.all()]

    async def active_with_partner_name(self) -> List[Tuple[ItemPartnerLink, str]]:
        result = await self.db.execute(
            select(ItemPartnerLink, Partner.name)
            .join(Partner, Partner.id == ItemPartnerLink.partner_id)
            .where(ItemPartnerLink.is_active.is_(True))
        )
        return [tuple(row) for row in result.all()]

    async def first_active_with_url(self, url: str) -> Optional[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink)
            .where(ItemPartnerLink.partner_url == url, ItemPartnerLink.is_active.is_(True))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def first_active_url(self, item_id: int, partner_id: int) -> Optional[str]:
        result = await self.db.execute(
            select(ItemPartnerLink.partner_url)
            .where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.is_active.is_(True),
            )
            .limit(1)
        )
        return result.scalar()

    async def active_for_item(self, item_id: int) -> List[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.is_active.is_(True),
            )
        )
        return list(result.scalars().all())

    async def with_url(self, url: str) -> List[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink).where(ItemPartnerLink.partner_url == url)
        )
        return list(result.scalars().all())

    async def upsert_active(self, item_id: int, partner_id: int, article: str, url: str) -> int:
        stmt = (
            pg_insert(ItemPartnerLink)
            .values(
                item_id=item_id,
                partner_id=partner_id,
                partner_article=article,
                partner_url=url,
                is_active=True,
            )
            .on_conflict_do_update(
                index_elements=["item_id", "partner_id", "partner_article"],
                set_={"partner_url": url, "is_active": True},
            )
            .returning(ItemPartnerLink.id)
        )
        return (await self.db.execute(stmt)).scalar_one()

    async def active_ids_for_partner(self, partner_id: int) -> List[int]:
        result = await self.db.execute(
            select(ItemPartnerLink.id).where(
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.is_active.is_(True),
            )
        )
        return list(result.scalars().all())

    async def active_for_partner(
        self, partner_id: int
    ) -> List[Tuple[ItemPartnerLink, Item, Optional[ItemPrice]]]:
        result = await self.db.execute(
            select(ItemPartnerLink, Item, ItemPrice)
            .join(Item, Item.id == ItemPartnerLink.item_id)
            .outerjoin(
                ItemPrice,
                and_(
                    ItemPrice.item_id == ItemPartnerLink.item_id,
                    ItemPrice.partner_id == ItemPartnerLink.partner_id,
                ),
            )
            .where(
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.is_active.is_(True),
            )
            .order_by(ItemPartnerLink.created_at.desc())
        )
        return [tuple(row) for row in result.all()]

    async def problems(self, stale_before: datetime) -> List[Tuple[ItemPartnerLink, Item, Partner]]:
        result = await self.db.execute(
            select(ItemPartnerLink, Item, Partner)
            .join(Item, Item.id == ItemPartnerLink.item_id)
            .join(Partner, Partner.id == ItemPartnerLink.partner_id)
            .where(
                ItemPartnerLink.is_active.is_(True),
                ItemPartnerLink.last_attempt_at.isnot(None),
                or_(
                    ItemPartnerLink.consecutive_failures > 0,
                    ItemPartnerLink.last_success_at.is_(None),
                    ItemPartnerLink.last_success_at < stale_before,
                ),
            )
            .order_by(
                ItemPartnerLink.consecutive_failures.desc(),
                ItemPartnerLink.last_success_at.asc().nulls_first(),
            )
        )
        return [tuple(row) for row in result.all()]


class ScrapingTaskRepository(BaseRepository[ScrapingTask]):
    def __init__(self, db: AsyncSession):
        super().__init__(ScrapingTask, db)

    async def count_completed(self) -> int:
        result = await self.db.execute(
            select(func.count()).select_from(ScrapingTask).where(ScrapingTask.status == "completed")
        )
        return result.scalar_one()

    async def recent(self, skip: int, limit: int) -> List[ScrapingTask]:
        result = await self.db.execute(
            select(ScrapingTask).order_by(ScrapingTask.created_at.desc()).offset(skip).limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_user(
        self, user_id: int, skip: int = 0, limit: int = 100
    ) -> List[ScrapingTask]:
        result = await self.db.execute(
            select(ScrapingTask)
            .where(ScrapingTask.created_by_id == user_id)
            .order_by(ScrapingTask.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
