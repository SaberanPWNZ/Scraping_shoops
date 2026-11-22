from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.domain.models.item import Item, ItemPartnerLink, ItemPrice
from app.domain.models.partner import (
    Partner,
    PartnerItem,
    PriceHistory,
    ProductData,
    ProductURL,
    URLMatch,
)
from app.domain.models.user import User
from app.services.scraping.partner_detector import PartnerDetector

router = APIRouter()


class ProductDataOut(BaseModel):
    id: int
    title: str
    price: Optional[float] = None
    rrp_price: Optional[float] = None
    article: Optional[str] = None
    ean: Optional[str] = None
    availability: Optional[str] = None
    image_url: Optional[str] = None
    scraped_at: datetime

    class Config:
        from_attributes = True


class LinkedItemOut(BaseModel):
    id: int
    name: str
    article: Optional[str] = None


class TrackedURLOut(BaseModel):
    id: int
    url: str
    partner: str
    is_processed: bool
    scraped_data: Optional[ProductDataOut] = None
    linked_item: Optional[LinkedItemOut] = None
    created_at: datetime


class AddURLIn(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v


class LinkItemIn(BaseModel):
    item_id: int


async def _build_tracked_url_out(url_obj: ProductURL, db: AsyncSession) -> TrackedURLOut:
    pd_result = await db.execute(
        select(ProductData).where(ProductData.product_url_id == url_obj.id)
    )
    scraped = pd_result.scalar_one_or_none()

    linked_item = None
    if scraped:
        match_result = await db.execute(
            select(URLMatch)
            .where(
                URLMatch.product_data_id == scraped.id,
                URLMatch.is_confirmed.is_(True),
            )
            .limit(1)
        )
        match = match_result.scalar_one_or_none()
        if match:
            item = await db.get(Item, match.item_id)
            if item:
                linked_item = LinkedItemOut(id=item.id, name=item.name, article=item.article)

    return TrackedURLOut(
        id=url_obj.id,
        url=url_obj.url,
        partner=url_obj.partner,
        is_processed=url_obj.is_processed,
        scraped_data=ProductDataOut.model_validate(scraped) if scraped else None,
        linked_item=linked_item,
        created_at=url_obj.created_at,
    )


@router.get("/urls", response_model=List[TrackedURLOut])
async def list_tracked_urls(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ProductURL)
        .where(ProductURL.user_id == current_user.id)
        .order_by(ProductURL.created_at.desc())
    )
    urls = result.scalars().all()
    return [await _build_tracked_url_out(u, db) for u in urls]


@router.post("/urls", response_model=TrackedURLOut, status_code=status.HTTP_201_CREATED)
async def add_tracked_url(
    body: AddURLIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(ProductURL).where(
            ProductURL.user_id == current_user.id,
            ProductURL.url == body.url,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "URL is already being tracked")

    partner = PartnerDetector.detect_partner(body.url)
    product_url = ProductURL(url=body.url, partner=partner, user_id=current_user.id)
    db.add(product_url)
    await db.commit()
    await db.refresh(product_url)

    from app.tasks.worker import scrape_product_url

    scrape_product_url.delay(product_url.id)

    return TrackedURLOut(
        id=product_url.id,
        url=product_url.url,
        partner=product_url.partner,
        is_processed=False,
        scraped_data=None,
        linked_item=None,
        created_at=product_url.created_at,
    )


@router.delete("/urls/{url_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_tracked_url(
    url_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    url_obj = await db.get(ProductURL, url_id)
    if not url_obj or url_obj.user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "URL not found")
    await db.delete(url_obj)
    await db.commit()


@router.post("/urls/{url_id}/link", response_model=TrackedURLOut)
async def link_url_to_item(
    url_id: int,
    body: LinkItemIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    url_obj = await db.get(ProductURL, url_id)
    if not url_obj or url_obj.user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "URL not found")
    if not url_obj.is_processed:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "URL has not been scraped yet")

    pd_result = await db.execute(select(ProductData).where(ProductData.product_url_id == url_id))
    scraped = pd_result.scalar_one_or_none()
    if not scraped:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No scraped data available")

    item = await db.get(Item, body.item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")

    partner_result = await db.execute(select(Partner).where(Partner.slug == url_obj.partner))
    partner = partner_result.scalar_one_or_none()
    if not partner:
        partner = Partner(
            name=url_obj.partner.replace("-", " ").title(),
            slug=url_obj.partner,
            web_site=None,
            is_active=True,
        )
        db.add(partner)
        await db.flush()

    url_path_parts = url_obj.url.rstrip("/").split("/")
    article = (
        scraped.article or next((seg for seg in reversed(url_path_parts) if seg), "unknown")[:50]
    )

    pi_result = await db.execute(
        select(PartnerItem).where(
            PartnerItem.partner_id == partner.id,
            PartnerItem.article == article,
        )
    )
    partner_item = pi_result.scalar_one_or_none()
    if not partner_item:
        partner_item = PartnerItem(
            partner_id=partner.id,
            article=article,
            price=scraped.price,
            availability=scraped.availability or "unknown",
        )
        db.add(partner_item)
        await db.flush()
    else:
        partner_item.price = scraped.price
        partner_item.availability = scraped.availability or partner_item.availability

    stmt = (
        pg_insert(ItemPartnerLink)
        .values(
            item_id=body.item_id,
            partner_id=partner.id,
            partner_article=article,
            partner_url=url_obj.url,
            is_active=True,
        )
        .on_conflict_do_update(
            index_elements=["item_id", "partner_id", "partner_article"],
            set_={"partner_url": url_obj.url, "is_active": True},
        )
        .returning(ItemPartnerLink.id)
    )
    link_id = (await db.execute(stmt)).scalar_one()

    ip_result = await db.execute(
        select(ItemPrice).where(
            ItemPrice.item_id == body.item_id,
            ItemPrice.partner_id == partner.id,
        )
    )
    item_price = ip_result.scalar_one_or_none()
    if scraped.price is not None:
        is_available = scraped.availability == "in_stock"
        if not item_price:
            db.add(
                ItemPrice(
                    item_id=body.item_id,
                    partner_id=partner.id,
                    price=scraped.price,
                    is_available=is_available,
                )
            )
        else:
            item_price.price = scraped.price
            item_price.is_available = is_available

    um_result = await db.execute(
        select(URLMatch).where(
            URLMatch.product_data_id == scraped.id,
            URLMatch.item_id == body.item_id,
        )
    )
    match = um_result.scalar_one_or_none()
    if not match:
        db.add(
            URLMatch(
                product_data_id=scraped.id,
                item_id=body.item_id,
                item_name=item.name,
                confidence_level="manual",
                confidence_score=1.0,
                match_reasons=["manual"],
                is_confirmed=True,
                confirmed_by_id=current_user.id,
                confirmed_at=datetime.now(timezone.utc),
            )
        )
    else:
        match.is_confirmed = True
        match.confidence_level = "manual"
        match.confidence_score = 1.0
        match.confirmed_by_id = current_user.id
        match.confirmed_at = datetime.now(timezone.utc)

    if scraped.price is not None:
        db.add(PriceHistory(partner_item_id=partner_item.id, price=scraped.price))

    await db.commit()

    from app.tasks.worker import scrape_item_link

    scrape_item_link.delay(link_id)

    return await _build_tracked_url_out(url_obj, db)


@router.delete("/urls/{url_id}/link", response_model=TrackedURLOut)
async def unlink_url_from_item(
    url_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    url_obj = await db.get(ProductURL, url_id)
    if not url_obj or url_obj.user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "URL not found")

    pd_result = await db.execute(select(ProductData).where(ProductData.product_url_id == url_id))
    scraped = pd_result.scalar_one_or_none()
    if scraped:
        match_result = await db.execute(
            select(URLMatch).where(
                URLMatch.product_data_id == scraped.id,
                URLMatch.is_confirmed.is_(True),
            )
        )
        for match in match_result.scalars().all():
            match.is_confirmed = False

    link_result = await db.execute(
        select(ItemPartnerLink).where(ItemPartnerLink.partner_url == url_obj.url)
    )
    for link in link_result.scalars().all():
        link.is_active = False

    await db.commit()
    return await _build_tracked_url_out(url_obj, db)


@router.post("/urls/{url_id}/refresh", response_model=TrackedURLOut)
async def refresh_tracked_url(
    url_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    url_obj = await db.get(ProductURL, url_id)
    if not url_obj or url_obj.user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "URL not found")

    url_obj.is_processed = False
    await db.commit()

    from app.tasks.worker import scrape_product_url

    scrape_product_url.delay(url_id)

    return await _build_tracked_url_out(url_obj, db)
