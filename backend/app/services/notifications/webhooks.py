"""Forwards price and availability events to user-configured webhooks."""

from app.services.notifications.events import AvailabilityChanged, PriceChanged


def _base_payload(link) -> dict:
    return {
        "item_id": link.item_id,
        "item_name": link.item_name,
        "partner_id": link.partner_id,
        "partner_name": link.partner_name,
    }


async def _dispatch(event_type: str, payload: dict) -> None:
    from app.core.database import AsyncSessionLocal
    from app.services.webhook_service import dispatch_webhooks

    async with AsyncSessionLocal() as db:
        await dispatch_webhooks(db, event_type, payload)


async def on_price_changed(e: PriceChanged) -> None:
    await _dispatch(
        "price_change",
        {
            **_base_payload(e.link),
            "old_price": float(e.old_price),
            "new_price": float(e.new_price),
        },
    )


async def on_availability_changed(e: AvailabilityChanged) -> None:
    await _dispatch(
        "availability_change",
        {
            **_base_payload(e.link),
            "old_available": e.old_available,
            "new_available": e.new_available,
        },
    )


def register(bus) -> None:
    bus.subscribe(PriceChanged, on_price_changed)
    bus.subscribe(AvailabilityChanged, on_availability_changed)
