from typing import List, Optional
from datetime import datetime, timezone
import asyncio
import csv
import io
import json

from fastapi import APIRouter, Depends, Query, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select, and_, func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import get_current_staff_user, get_current_user
from app.services.link_health import link_health_fields
from app.domain.models.item import (
    Item,
    ItemPrice,
    ItemPartnerLink,
    ItemPriceHistory,
    ScrapingTask,
)
from app.domain.models.partner import Partner
from app.domain.models.user import User
from app.domain.schemas.item import ItemResponse, ItemCreate, ItemUpdate
from app.services.item_service import ItemService
from app.api.deps import get_item_service

from app.core.redis import get_redis as _get_redis

router = APIRouter()


def _init_scrape_progress(total: int):
    r = _get_redis()
    r.set("scrape_progress_total", total)
    r.set("scrape_progress_done", 0)
    r.close()


class ItemListOut(BaseModel):
    id: int
    name: str
    article: Optional[str] = None
    brand: Optional[str] = None
    ean: Optional[str] = None
    rrp_price: Optional[float] = None
    status: Optional[str] = None
    any_available: Optional[bool] = None
    partner_link_count: int = 0
    device_type: Optional[str] = None

    class Config:
        from_attributes = True


class PartnerPriceOut(BaseModel):
    link_id: Optional[int] = None
    partner_id: int
    partner_name: str
    partner_slug: str
    price: Optional[float] = None
    is_available: bool = False
    partner_url: Optional[str] = None
    partner_article: Optional[str] = None
    last_checked: Optional[datetime] = None
    health: Optional[str] = None
    last_attempt_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None
    consecutive_failures: int = 0


class ItemDetailOut(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    original_url: Optional[str] = None
    image_url: Optional[str] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    article: Optional[str] = None
    rrp_price: Optional[float] = None
    status: Optional[str] = None
    ean: Optional[str] = None
    warranty: Optional[str] = None
    device_type: Optional[str] = None
    partner_prices: List[PartnerPriceOut]

    class Config:
        from_attributes = True


class PriceHistoryPointOut(BaseModel):
    partner_id: int
    partner_name: str
    price: float
    is_available: bool
    recorded_at: datetime


@router.get("/{item_id}/price-history", response_model=List[PriceHistoryPointOut])
async def get_item_price_history(
    item_id: int,
    days: int = Query(default=90, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(Item, item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")

    from datetime import timedelta

    since = datetime.now(timezone.utc) - timedelta(days=days)

    result = await db.execute(
        select(ItemPriceHistory, Partner.name)
        .join(Partner, ItemPriceHistory.partner_id == Partner.id)
        .where(
            ItemPriceHistory.item_id == item_id,
            ItemPriceHistory.recorded_at >= since,
        )
        .order_by(ItemPriceHistory.recorded_at)
    )

    return [
        PriceHistoryPointOut(
            partner_id=row.ItemPriceHistory.partner_id,
            partner_name=row.name,
            price=float(row.ItemPriceHistory.price),
            is_available=row.ItemPriceHistory.is_available,
            recorded_at=row.ItemPriceHistory.recorded_at,
        )
        for row in result.all()
    ]


class PartnerInsight(BaseModel):
    partner_id: int
    partner_name: str
    min_30d: Optional[float] = None
    avg_90d: Optional[float] = None
    current_price: Optional[float] = None
    below_avg_90d: bool = False


class PriceInsightsOut(BaseModel):
    partners: List[PartnerInsight]


@router.get("/{item_id}/price-insights", response_model=PriceInsightsOut)
async def get_price_insights(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(Item, item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")

    from datetime import timedelta

    now = datetime.now(timezone.utc)
    since_30 = now - timedelta(days=30)
    since_90 = now - timedelta(days=90)

    min_30_q = await db.execute(
        select(
            ItemPriceHistory.partner_id,
            Partner.name,
            sa_func.min(ItemPriceHistory.price),
        )
        .join(Partner, ItemPriceHistory.partner_id == Partner.id)
        .where(
            ItemPriceHistory.item_id == item_id,
            ItemPriceHistory.recorded_at >= since_30,
        )
        .group_by(ItemPriceHistory.partner_id, Partner.name)
    )
    min_30_map = {row[0]: (row[1], float(row[2])) for row in min_30_q.all()}

    avg_90_q = await db.execute(
        select(
            ItemPriceHistory.partner_id,
            Partner.name,
            sa_func.avg(ItemPriceHistory.price),
        )
        .join(Partner, ItemPriceHistory.partner_id == Partner.id)
        .where(
            ItemPriceHistory.item_id == item_id,
            ItemPriceHistory.recorded_at >= since_90,
        )
        .group_by(ItemPriceHistory.partner_id, Partner.name)
    )
    avg_90_map = {row[0]: (row[1], float(row[2])) for row in avg_90_q.all()}

    current_q = await db.execute(
        select(ItemPrice.partner_id, ItemPrice.price).where(ItemPrice.item_id == item_id)
    )
    current_map = {row[0]: float(row[1]) for row in current_q.all()}

    partner_ids = set(min_30_map) | set(avg_90_map) | set(current_map)

    partners = []
    for pid in partner_ids:
        name = min_30_map.get(pid, (None,))[0] or avg_90_map.get(pid, (None,))[0] or str(pid)
        min_30 = min_30_map.get(pid, (None, None))[1]
        avg_90 = avg_90_map.get(pid, (None, None))[1]
        current = current_map.get(pid)
        partners.append(
            PartnerInsight(
                partner_id=pid,
                partner_name=name,
                min_30d=min_30,
                avg_90d=round(avg_90, 2) if avg_90 else None,
                current_price=current,
                below_avg_90d=current is not None and avg_90 is not None and current < avg_90,
            )
        )

    return PriceInsightsOut(partners=partners)


@router.get("/", response_model=List[ItemListOut])
async def list_items(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Item)
        .options(selectinload(Item.prices), selectinload(Item.partner_links))
        .order_by(Item.name)
        .offset(skip)
        .limit(limit)
    )
    items = result.scalars().all()

    seen_articles: dict[str, Item] = {}
    for item in items:
        key = (item.article or "").strip().upper()
        if not key:
            seen_articles[f"__id_{item.id}"] = item
            continue
        if key not in seen_articles:
            seen_articles[key] = item
        else:
            existing = seen_articles[key]
            has_prices = bool(item.prices)
            existing_has_prices = bool(existing.prices)
            has_status = bool(item.status)
            existing_has_status = bool(existing.status)
            if has_prices and not existing_has_prices:
                seen_articles[key] = item
            elif has_prices == existing_has_prices and has_status and not existing_has_status:
                seen_articles[key] = item

    return [
        ItemListOut(
            id=item.id,
            name=item.name,
            article=item.article,
            brand=item.brand,
            ean=item.ean,
            rrp_price=float(item.rrp_price) if item.rrp_price else None,
            status=item.status,
            any_available=any(p.is_available for p in item.prices) if item.prices else None,
            partner_link_count=len([lnk for lnk in item.partner_links if lnk.is_active]),
            device_type=item.device_type,
        )
        for item in seen_articles.values()
    ]


@router.get("/device-types", response_model=List[str])
async def list_device_types(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import distinct

    result = await db.execute(
        select(distinct(Item.device_type))
        .where(Item.device_type.isnot(None))
        .order_by(Item.device_type)
    )
    return [row[0] for row in result.all()]


@router.get("/search", response_model=List[ItemListOut])
async def search_items(
    name: str = Query(..., min_length=1),
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import or_

    result = await db.execute(
        select(Item)
        .options(selectinload(Item.prices), selectinload(Item.partner_links))
        .where(or_(Item.name.ilike(f"%{name}%"), Item.article.ilike(f"%{name}%")))
        .limit(limit)
    )
    items = result.scalars().all()
    seen_articles: dict[str, Item] = {}
    for item in items:
        key = (item.article or "").strip().upper()
        if not key:
            seen_articles[f"__id_{item.id}"] = item
            continue
        if key not in seen_articles:
            seen_articles[key] = item
        else:
            existing = seen_articles[key]
            if bool(item.prices) and not bool(existing.prices):
                seen_articles[key] = item
            elif bool(item.prices) == bool(existing.prices) and item.status and not existing.status:
                seen_articles[key] = item
    return [
        ItemListOut(
            id=item.id,
            name=item.name,
            article=item.article,
            brand=item.brand,
            ean=item.ean,
            rrp_price=float(item.rrp_price) if item.rrp_price else None,
            status=item.status,
            any_available=any(p.is_available for p in item.prices) if item.prices else None,
            partner_link_count=len([lnk for lnk in item.partner_links if lnk.is_active]),
            device_type=item.device_type,
        )
        for item in seen_articles.values()
    ]


@router.get("/dumping-csv")
async def dumping_csv(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    dumping_result = await db.execute(
        select(
            Item.article,
            Item.name,
            Item.brand,
            Item.rrp_price,
            ItemPrice.price,
            ItemPrice.is_available,
            Partner.name.label("partner_name"),
        )
        .join(ItemPrice, ItemPrice.item_id == Item.id)
        .join(Partner, Partner.id == ItemPrice.partner_id)
        .where(
            and_(
                Item.rrp_price.isnot(None),
                ItemPrice.price < Item.rrp_price,
                ItemPrice.is_available.is_(True),
            )
        )
        .order_by(Partner.name, Item.article)
    )
    rows = dumping_result.all()

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Партнер",
            "Артикул",
            "Назва",
            "Бренд",
            "Ціна партнера",
            "РРЦ",
            "Різниця",
            "Наявність",
        ]
    )

    for row in rows:
        rrp = float(row.rrp_price)
        price = float(row.price)
        writer.writerow(
            [
                row.partner_name,
                row.article or "",
                row.name,
                row.brand or "",
                price,
                rrp,
                round(price - rrp, 2),
                "Так" if row.is_available else "Ні",
            ]
        )

    buf.seek(0)
    filename = f"dumping_{datetime.now().strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/dumping-report")
async def dumping_report(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    dumping_result = await db.execute(
        select(
            Item.id,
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
        .where(
            and_(
                Item.rrp_price.isnot(None),
                ItemPrice.price < Item.rrp_price,
                ItemPrice.is_available.is_(True),
            )
        )
        .order_by(Partner.name, Item.article)
    )
    rows = dumping_result.all()
    return [
        {
            "item_id": r.id,
            "article": r.article,
            "name": r.name,
            "brand": r.brand,
            "rrp_price": float(r.rrp_price),
            "partner_price": float(r.price),
            "diff": round(float(r.price) - float(r.rrp_price), 2),
            "is_available": r.is_available,
            "partner_id": r.partner_id,
            "partner_name": r.partner_name,
        }
        for r in rows
    ]


@router.get("/{item_id}", response_model=ItemDetailOut)
async def get_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(Item, item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")

    prices_result = await db.execute(select(ItemPrice).where(ItemPrice.item_id == item_id))
    item_prices = prices_result.scalars().all()

    links_result = await db.execute(
        select(ItemPartnerLink).where(
            ItemPartnerLink.item_id == item_id,
            ItemPartnerLink.is_active.is_(True),
        )
    )
    links = {link.partner_id: link for link in links_result.scalars().all()}

    prices_by_partner = {ip.partner_id: ip for ip in item_prices}

    all_partner_ids = set(links.keys()) | set(prices_by_partner.keys())
    partners_result = await db.execute(select(Partner).where(Partner.id.in_(all_partner_ids)))
    partners_map = {p.id: p for p in partners_result.scalars().all()}

    seen_partner_ids = set()
    partner_prices = []

    for link in links.values():
        partner = partners_map.get(link.partner_id)
        if not partner:
            continue
        ip = prices_by_partner.get(link.partner_id)
        seen_partner_ids.add(link.partner_id)
        partner_prices.append(
            PartnerPriceOut(
                link_id=link.id,
                partner_id=partner.id,
                partner_name=partner.name,
                partner_slug=partner.slug,
                price=float(ip.price) if ip and ip.price else None,
                is_available=ip.is_available if ip else False,
                partner_url=link.partner_url,
                partner_article=link.partner_article,
                last_checked=ip.last_checked if ip else None,
                **link_health_fields(link),
            )
        )

    for ip in item_prices:
        if ip.partner_id in seen_partner_ids:
            continue
        partner = partners_map.get(ip.partner_id)
        if not partner:
            continue
        partner_prices.append(
            PartnerPriceOut(
                link_id=None,
                partner_id=partner.id,
                partner_name=partner.name,
                partner_slug=partner.slug,
                price=float(ip.price) if ip.price else None,
                is_available=ip.is_available,
                partner_url=None,
                partner_article=None,
                last_checked=ip.last_checked,
            )
        )

    return ItemDetailOut(
        id=item.id,
        name=item.name,
        description=item.description,
        original_url=item.original_url,
        image_url=item.image_url,
        category=item.category,
        brand=item.brand,
        model=item.model,
        article=item.article,
        rrp_price=float(item.rrp_price) if item.rrp_price else None,
        status=item.status,
        ean=item.ean,
        warranty=item.warranty,
        device_type=item.device_type,
        partner_prices=partner_prices,
    )


@router.post("/scrape-all", status_code=status.HTTP_202_ACCEPTED)
async def scrape_all_items(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ItemPartnerLink.id).where(ItemPartnerLink.is_active.is_(True)))
    link_ids = [row[0] for row in result.all()]
    _init_scrape_progress(len(link_ids))
    from app.tasks.worker import scrape_item_link

    for link_id in link_ids:
        scrape_item_link.delay(link_id)
    task = ScrapingTask(
        name="Оновити всі ціни партнерів",
        url="all-links",
        status="completed",
        created_by_id=current_user.id,
        items_found=len(link_ids),
        completed_at=datetime.now(timezone.utc),
    )
    db.add(task)
    await db.commit()
    return {"queued": len(link_ids)}


@router.get("/scrape-progress")
async def scrape_progress_sse(token: str = Query(...)):
    from app.core.security import decode_token, verify_token_type

    try:
        token_payload = decode_token(token)
        verify_token_type(token_payload, "access")
    except Exception:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")

    async def event_stream():
        prev_done = -1
        while True:
            try:
                r = _get_redis()
                total = int(r.get("scrape_progress_total") or 0)
                done = int(r.get("scrape_progress_done") or 0)
                r.close()
            except Exception:
                total, done = 0, 0
            if done != prev_done or prev_done == -1:
                prev_done = done
                data = json.dumps({"total": total, "done": done})
                yield f"data: {data}\n\n"
            if total > 0 and done >= total:
                break
            await asyncio.sleep(2)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/scrape-bulk", status_code=status.HTTP_202_ACCEPTED)
async def scrape_bulk_items(
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item_ids = payload.get("item_ids", [])
    if not item_ids or not isinstance(item_ids, list):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "item_ids required")
    result = await db.execute(
        select(ItemPartnerLink.id).where(
            ItemPartnerLink.item_id.in_(item_ids),
            ItemPartnerLink.is_active.is_(True),
        )
    )
    link_ids = [row[0] for row in result.all()]
    _init_scrape_progress(len(link_ids))
    from app.tasks.worker import scrape_item_link

    for link_id in link_ids:
        scrape_item_link.delay(link_id)
    task = ScrapingTask(
        name=f"Bulk: оновити ціни {len(item_ids)} товарів",
        url="bulk-scrape",
        status="completed",
        created_by_id=current_user.id,
        items_found=len(link_ids),
        completed_at=datetime.now(timezone.utc),
    )
    db.add(task)
    await db.commit()
    return {"queued": len(link_ids)}


@router.delete("/{item_id}/prices/{partner_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item_price(
    item_id: int,
    partner_id: int,
    current_user: User = Depends(get_current_staff_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ItemPrice).where(
            ItemPrice.item_id == item_id,
            ItemPrice.partner_id == partner_id,
        )
    )
    price = result.scalar_one_or_none()
    if not price:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Price not found")
    await db.delete(price)
    await db.commit()


@router.post("/{item_id}/scrape", status_code=status.HTTP_202_ACCEPTED)
async def scrape_item_links(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(Item, item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")

    result = await db.execute(
        select(ItemPartnerLink).where(
            ItemPartnerLink.item_id == item_id,
            ItemPartnerLink.is_active.is_(True),
        )
    )
    links = result.scalars().all()
    if not links:
        return {"queued": 0}

    from app.tasks.worker import scrape_item_link

    for link in links:
        scrape_item_link.delay(link.id)

    task = ScrapingTask(
        name=f"Оновити ціни: {item.name}",
        url=f"item/{item_id}",
        status="completed",
        created_by_id=current_user.id,
        items_found=len(links),
        completed_at=datetime.now(timezone.utc),
    )
    db.add(task)
    await db.commit()

    return {"queued": len(links)}


@router.post("/", response_model=ItemResponse)
async def create_item(
    item_data: ItemCreate,
    current_user: User = Depends(get_current_staff_user),
    item_service: ItemService = Depends(get_item_service),
):
    return await item_service.create_item(item_data)


@router.put("/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: int,
    item_data: ItemUpdate,
    current_user: User = Depends(get_current_staff_user),
    item_service: ItemService = Depends(get_item_service),
):
    return await item_service.update_item(item_id, item_data)


@router.delete("/{item_id}", status_code=204)
async def delete_item(
    item_id: int,
    current_user: User = Depends(get_current_staff_user),
    item_service: ItemService = Depends(get_item_service),
):
    await item_service.delete_item(item_id)
