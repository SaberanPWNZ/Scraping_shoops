import asyncio
import csv
import io
import json
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict

from app.api.deps import get_item_service
from app.core.dependencies import get_current_staff_user, get_current_user
from app.core.security import decode_token, verify_token_type
from app.domain.models.item import Item
from app.domain.models.user import User
from app.domain.schemas.item import ItemCreate, ItemResponse, ItemUpdate
from app.services.errors import ConflictError
from app.services.item_service import ItemService, PartnerPrice
from app.services.link_health import link_health_fields
from app.services.scrape_progress import ScrapeProgress

router = APIRouter()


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

    model_config = ConfigDict(from_attributes=True)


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

    model_config = ConfigDict(from_attributes=True)


class PriceHistoryPointOut(BaseModel):
    partner_id: int
    partner_name: str
    price: float
    is_available: bool
    recorded_at: datetime


class PartnerInsight(BaseModel):
    partner_id: int
    partner_name: str
    min_30d: Optional[float] = None
    avg_90d: Optional[float] = None
    current_price: Optional[float] = None
    below_avg_90d: bool = False


class PriceInsightsOut(BaseModel):
    partners: List[PartnerInsight]


class BulkScrapeIn(BaseModel):
    item_ids: List[int] = []


def _list_out(item: Item) -> ItemListOut:
    return ItemListOut(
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


def _partner_price_out(pp: PartnerPrice) -> PartnerPriceOut:
    ip, link = pp.price, pp.link
    link_fields = {}
    if link is not None:
        link_fields = {
            "link_id": link.id,
            "partner_url": link.partner_url,
            "partner_article": link.partner_article,
            **link_health_fields(link),
        }
    return PartnerPriceOut(
        partner_id=pp.partner.id,
        partner_name=pp.partner.name,
        partner_slug=pp.partner.slug,
        price=float(ip.price) if ip and ip.price else None,
        is_available=ip.is_available if ip else False,
        last_checked=ip.last_checked if ip else None,
        **link_fields,
    )


def _dumping_dict(row) -> dict:
    return {
        "item_id": row.item_id,
        "article": row.article,
        "name": row.name,
        "brand": row.brand,
        "rrp_price": float(row.rrp_price),
        "partner_price": float(row.price),
        "diff": round(float(row.price) - float(row.rrp_price), 2),
        "is_available": row.is_available,
        "partner_id": row.partner_id,
        "partner_name": row.partner_name,
    }


_DUMPING_CSV_HEADER = [
    "Партнер",
    "Артикул",
    "Назва",
    "Бренд",
    "Ціна партнера",
    "РРЦ",
    "Різниця",
    "Наявність",
]


def _dumping_csv_row(row) -> list:
    rrp, price = float(row.rrp_price), float(row.price)
    return [
        row.partner_name,
        row.article or "",
        row.name,
        row.brand or "",
        price,
        rrp,
        round(price - rrp, 2),
        "Так" if row.is_available else "Ні",
    ]


@router.get("/", response_model=List[ItemListOut])
async def list_items(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [_list_out(item) for item in await service.list(skip, limit)]


@router.post("/", response_model=ItemResponse)
async def create_item(
    item_data: ItemCreate,
    current_user: User = Depends(get_current_staff_user),
    service: ItemService = Depends(get_item_service),
):
    return await service.create(item_data)


@router.get("/device-types", response_model=List[str])
async def list_device_types(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return await service.device_types()


@router.get("/search", response_model=List[ItemListOut])
async def search_items(
    name: str = Query(..., min_length=1),
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [_list_out(item) for item in await service.search(name, limit)]


@router.get("/dumping-csv")
async def dumping_csv(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(_DUMPING_CSV_HEADER)
    writer.writerows(_dumping_csv_row(row) for row in await service.dumping())

    filename = f"dumping_{datetime.now().strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/dumping-report")
async def dumping_report(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [_dumping_dict(row) for row in await service.dumping()]


@router.post("/scrape-all", status_code=status.HTTP_202_ACCEPTED)
async def scrape_all_items(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return {"queued": await service.queue_all(current_user.id)}


@router.post("/scrape-bulk", status_code=status.HTTP_202_ACCEPTED)
async def scrape_bulk_items(
    payload: BulkScrapeIn,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    if not payload.item_ids:
        raise ConflictError("item_ids required")
    return {"queued": await service.queue_items(payload.item_ids, current_user.id)}


@router.get("/scrape-progress")
async def scrape_progress_sse(token: str = Query(...)):
    try:
        verify_token_type(decode_token(token), "access")
    except Exception:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")

    progress = ScrapeProgress()

    async def event_stream():
        prev_done = -1
        while True:
            total, done = progress.read()
            if done != prev_done:
                prev_done = done
                yield f"data: {json.dumps({'total': total, 'done': done})}\n\n"
            if total > 0 and done >= total:
                break
            await asyncio.sleep(2)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{item_id}", response_model=ItemDetailOut)
async def get_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    item, partner_prices = await service.detail(item_id)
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
        partner_prices=[_partner_price_out(pp) for pp in partner_prices],
    )


@router.put("/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: int,
    item_data: ItemUpdate,
    current_user: User = Depends(get_current_staff_user),
    service: ItemService = Depends(get_item_service),
):
    return await service.update(item_id, item_data)


@router.delete("/{item_id}", status_code=204)
async def delete_item(
    item_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: ItemService = Depends(get_item_service),
):
    await service.delete(item_id)


@router.get("/{item_id}/price-history", response_model=List[PriceHistoryPointOut])
async def get_item_price_history(
    item_id: int,
    days: int = Query(default=90, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [
        PriceHistoryPointOut(
            partner_id=record.partner_id,
            partner_name=partner_name,
            price=float(record.price),
            is_available=record.is_available,
            recorded_at=record.recorded_at,
        )
        for record, partner_name in await service.price_history(item_id, days)
    ]


@router.get("/{item_id}/price-insights", response_model=PriceInsightsOut)
async def get_price_insights(
    item_id: int,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    insights = await service.price_insights(item_id)
    return PriceInsightsOut(partners=[PartnerInsight(**i) for i in insights])


@router.post("/{item_id}/scrape", status_code=status.HTTP_202_ACCEPTED)
async def scrape_item_links(
    item_id: int,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return {"queued": await service.queue_item(item_id, current_user.id)}


@router.delete("/{item_id}/prices/{partner_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item_price(
    item_id: int,
    partner_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: ItemService = Depends(get_item_service),
):
    await service.delete_price(item_id, partner_id)
