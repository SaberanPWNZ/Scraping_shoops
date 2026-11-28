import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.api.deps import get_item_service
from app.api.responses import csv_download
from app.core.dependencies import get_current_staff_user, get_current_user
from app.core.security import decode_token, verify_token_type
from app.domain.models.user import User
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
)
from app.services import exports
from app.services.errors import ConflictError
from app.services.item_service import ItemService
from app.services.scrape_progress import ScrapeProgress

router = APIRouter()


@router.get("/", response_model=list[ItemListOut])
async def list_items(
    skip: int = 0,
    limit: int = 100,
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
    limit: int = 100,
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


@router.get("/dumping-report")
async def dumping_report(
    current_user: User = Depends(get_current_user),
    service: ItemService = Depends(get_item_service),
):
    return [DumpingRowOut.from_row(row) for row in await service.dumping()]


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
    except Exception as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token") from exc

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
