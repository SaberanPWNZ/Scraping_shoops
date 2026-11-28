from sqlalchemy import String, case, cast, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.models.item import (
    Item,
    ItemPrice,
    article_key,
    article_key_sql,
)
from app.infrastructure.repositories.base import BaseRepository


class ItemRepository(BaseRepository[Item]):
    def __init__(self, db: AsyncSession):
        super().__init__(Item, db)

    async def get_by_article(self, article: str) -> Item | None:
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

    async def get_with_prices(self, item_id: int) -> Item | None:
        result = await self.db.execute(
            select(Item).options(selectinload(Item.prices)).where(Item.id == item_id)
        )
        return result.scalar_one_or_none()

    async def search_by_name(self, name: str, limit: int = 10) -> list[Item]:
        result = await self.db.execute(
            select(Item)
            .where(or_(Item.name.ilike(f"%{name}%"), Item.article.ilike(f"%{name}%")))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_with_prices_and_links(self, skip: int, limit: int) -> list[Item]:
        result = await self.db.execute(
            select(Item)
            .options(selectinload(Item.prices), selectinload(Item.partner_links))
            .order_by(Item.name)
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def search_with_prices_and_links(self, name: str, limit: int) -> list[Item]:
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

    async def device_types(self) -> list[str]:
        result = await self.db.execute(
            select(distinct(Item.device_type))
            .where(Item.device_type.isnot(None))
            .order_by(Item.device_type)
        )
        return [row[0] for row in result.all()]
