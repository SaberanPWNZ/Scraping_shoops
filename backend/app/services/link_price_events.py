from decimal import Decimal

from app.core.config import settings
from app.services.notifications.events import AvailabilityChanged, PriceChanged, RrpCrossed


def link_title(context) -> str:
    return f"{context.partner_name} · {context.item_name}"


def confirmed_availability(link, current: bool | None, seen: bool) -> bool:
    # Shops briefly show the opposite status; a change counts only once it repeats.
    if current is None or seen == current:
        link.pending_available, link.pending_available_count = None, 0
        return seen
    count = (link.pending_available_count or 0) + 1 if link.pending_available == seen else 1
    if count >= settings.AVAILABILITY_CONFIRM_SCRAPES:
        link.pending_available, link.pending_available_count = None, 0
        return seen
    link.pending_available, link.pending_available_count = seen, count
    return current


def change_events(
    context,
    old_price: Decimal | None,
    price: Decimal | None,
    old_available: bool | None,
    is_available: bool,
) -> list:
    events = []
    price_changed = old_price is not None and price is not None and old_price != price

    if price_changed and is_available:
        events.append(PriceChanged(context, old_price, price))

    if old_available is not None and old_available != is_available:
        events.append(AvailabilityChanged(context, old_available, is_available))

    rrp = context.rrp
    if price_changed or not is_available or price is None or rrp is None:
        return events
    was_below = old_price is not None and old_price < rrp
    if not was_below and price < rrp:
        events.append(RrpCrossed(context, price, below=True))
    elif was_below and price >= rrp:
        events.append(RrpCrossed(context, price, below=False))
    return events
