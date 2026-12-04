from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from itertools import groupby
from operator import itemgetter


@dataclass(frozen=True)
class RrpViolation:
    item_id: int
    article: str | None
    name: str
    rrp: Decimal
    min_price: Decimal
    max_deviation_pct: float
    started_at: datetime
    ended_at: datetime | None


def _below(price, available, rrp) -> bool:
    return bool(available) and price is not None and price < rrp


def _end_without_history(current, rrp, started_at: datetime) -> datetime | None:
    if current is None or _below(current.price, current.is_available, rrp):
        return None
    # History is written only when a price was found, so a lost price ends the breach silently.
    checked = current.last_checked
    return max(checked, started_at) if checked else None


def _violation(item, lowest: Decimal, started_at: datetime, ended_at) -> RrpViolation:
    rrp = item.rrp_price
    return RrpViolation(
        item_id=item.id,
        article=item.article,
        name=item.name,
        rrp=rrp,
        min_price=lowest,
        max_deviation_pct=round(float((lowest - rrp) / rrp * 100), 1),
        started_at=started_at,
        ended_at=ended_at,
    )


def rrp_violations(timeline: Iterable[tuple], items: dict, current: dict) -> list[RrpViolation]:
    found = []
    for item_id, records in groupby(timeline, key=itemgetter(0)):
        item = items.get(item_id)
        if item is None or not item.rrp_price:
            continue
        rrp = item.rrp_price
        started_at = lowest = None
        for _, price, available, recorded_at in records:
            if _below(price, available, rrp):
                if started_at is None:
                    started_at, lowest = recorded_at, price
                else:
                    lowest = min(lowest, price)
            elif started_at is not None:
                found.append(_violation(item, lowest, started_at, recorded_at))
                started_at = None
        if started_at is not None:
            ended_at = _end_without_history(current.get(item_id), rrp, started_at)
            found.append(_violation(item, lowest, started_at, ended_at))
    found.sort(key=lambda v: (v.ended_at is not None, -v.started_at.timestamp(), v.name))
    return found
