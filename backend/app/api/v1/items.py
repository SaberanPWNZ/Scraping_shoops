import asyncio

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.api.current_user import get_current_staff_user, get_current_user, get_current_user_id
from app.api.deps import get_item_service
from app.api.responses import csv_download
from app.core.config import settings
from app.domain.models.user import User
from app.schemas.common import QueuedOut, QueuedRunOut
from app.schemas.item import (
    BulkScrapeIn,
    DumpingRowOut,
    ItemCreate,
    ItemDetailOut,
    ItemListOut,
    ItemResponse,
    ItemUpdate,
    PartnerInsight,
    PriceHistoryPointOut,
    PriceInsightsOut,
    RrpChangeOut,
)
from app.services import exports
from app.services.errors import ConflictError
from app.services.item_service import ItemService
from app.services.scrape_progress import (
    RUN_ID_PATTERN,
    ScrapeProgress,
    StreamLimits,
    progress_events,
)

router = APIRouter()


@router.get("/", response_model=list[ItemListOut])
async def list_items(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=settings.ITEMS_MAX_PAGE_SIZE),
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [ItemListOut.from_item(item) for item in await service.list(skip, limit)]


@router.post("/", response_model=ItemResponse)
async def create_item(
    item_data: ItemCreate,
    current_user: User = Depends(get_current_staff_user),
    service: ItemService = Depends(get_item_service),
):
    return await service.create(item_data)


@router.get("/device-types", response_model=list[str])
async def list_device_types(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return await service.device_types()


@router.get("/search", response_model=list[ItemListOut])
async def search_items(
    name: str = Query(..., min_length=1),
    limit: int = Query(default=100, ge=1, le=settings.ITEMS_MAX_PAGE_SIZE),
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [ItemListOut.from_item(item) for item in await service.search(name, limit)]


@router.get("/dumping-csv")
async def dumping_csv(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return csv_download(exports.dumping_csv(await service.dumping()), "dumping")


@router.get("/dumping-report", response_model=list[DumpingRowOut])
async def dumping_report(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [DumpingRowOut.from_row(row) for row in await service.dumping()]


@router.post("/scrape-all", response_model=QueuedRunOut, status_code=status.HTTP_202_ACCEPTED)
async def scrape_all_items(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return (await service.queue_all(current_user.id))._asdict()


@router.post("/scrape-bulk", response_model=QueuedRunOut, status_code=status.HTTP_202_ACCEPTED)
async def scrape_bulk_items(
    payload: BulkScrapeIn,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    if not payload.item_ids:
        raise ConflictError("item_ids required")
    return (await service.queue_items(payload.item_ids, current_user.id))._asdict()


@router.get("/scrape-progress", dependencies=[Depends(get_current_user_id)])
async def scrape_progress_sse(run_id: str | None = Query(None, pattern=RUN_ID_PATTERN)):
    progress = ScrapeProgress()
    limits = StreamLimits(
        poll_seconds=settings.SCRAPE_PROGRESS_POLL_SECONDS,
        keepalive_seconds=settings.SCRAPE_PROGRESS_KEEPALIVE_SECONDS,
        idle_seconds=settings.SCRAPE_PROGRESS_IDLE_SECONDS,
        stall_seconds=settings.SCRAPE_PROGRESS_STALL_SECONDS,
    )

    return StreamingResponse(
        progress_events(lambda: asyncio.to_thread(progress.read, run_id), limits),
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
    return ItemDetailOut.from_item(item, partner_prices)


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


@router.get("/{item_id}/price-history", response_model=list[PriceHistoryPointOut])
async def get_item_price_history(
    item_id: int,
    days: int = Query(default=90, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [
        PriceHistoryPointOut.from_record(record, partner_name)
        for record, partner_name in await service.price_history(item_id, days)
    ]


@router.get("/{item_id}/rrp-history", response_model=list[RrpChangeOut])
async def get_item_rrp_history(
    item_id: int,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [
        RrpChangeOut(valid_from=valid_from, rrp_price=None if rrp is None else float(rrp))
        for valid_from, rrp in await service.rrp_history(item_id)
    ]


@router.get("/{item_id}/price-insights", response_model=PriceInsightsOut)
async def get_price_insights(
    item_id: int,
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    insights = await service.price_insights(item_id)
    return PriceInsightsOut(partners=[PartnerInsight(**i) for i in insights])


@router.post("/{item_id}/scrape", response_model=QueuedOut, status_code=status.HTTP_202_ACCEPTED)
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
