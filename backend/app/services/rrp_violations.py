from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from itertools import groupby
from operator import itemgetter

from app.domain.models.item import RRP_KNOWN_SINCE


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
    evidence_id: int | None = None


def below_rrp(price, available, rrp) -> bool:
    return bool(available) and price is not None and rrp is not None and price < rrp


def _deviation(price: Decimal, rrp: Decimal) -> float:
    return round(float((price - rrp) / rrp * 100), 1)


def _end_without_history(current, rrp, started_at: datetime) -> datetime | None:
    if current is None or below_rrp(current.price, current.is_available, rrp):
        return None
    # History is written only when a price was found, so a lost price ends the breach silently.
    checked = current.last_checked
    return max(checked, started_at) if checked else None


def _events(records, rrp_changes):
    # An RRP change and a price saved in the same transaction share a timestamp: RRP goes first.
    merged = [(at, 0, rrp, None) for at, rrp in rrp_changes]
    merged += [(at, 1, price, available) for _, price, available, at in records]
    return sorted(merged, key=itemgetter(0, 1))


class _Breach:
    def __init__(self, started_at: datetime, price: Decimal, rrp: Decimal):
        self.started_at = started_at
        self.price, self.rrp = price, rrp

    def observe(self, price: Decimal, rrp: Decimal) -> None:
        if _deviation(price, rrp) < _deviation(self.price, self.rrp):
            self.price, self.rrp = price, rrp

    def close(self, item, ended_at: datetime | None) -> RrpViolation:
        return RrpViolation(
            item_id=item.id,
            article=item.article,
            name=item.name,
            rrp=self.rrp,
            min_price=self.price,
            max_deviation_pct=_deviation(self.price, self.rrp),
            started_at=self.started_at,
            ended_at=ended_at,
        )


def _item_breaches(item, records, rrp_changes, current) -> list[RrpViolation]:
    found = []
    breach = None
    price = available = rrp = None
    for at, kind, value, flag in _events(records, rrp_changes):
        if kind == 0:
            rrp = value
        else:
            price, available = value, flag
        if below_rrp(price, available, rrp):
            if breach is None:
                breach = _Breach(at, price, rrp)
            else:
                breach.observe(price, rrp)
        elif breach is not None:
            found.append(breach.close(item, at))
            breach = None
    if breach is not None:
        ended_at = _end_without_history(current, item.rrp_price, breach.started_at)
        found.append(breach.close(item, ended_at))
    return found


def rrp_violations(
    timeline: Iterable[tuple],
    rrp_history: Iterable[tuple],
    items: dict,
    current: dict,
    since: datetime,
) -> list[RrpViolation]:
    changes = defaultdict(list)
    for item_id, valid_from, rrp in rrp_history:
        changes[item_id].append((valid_from, rrp))
    found = []
    for item_id, records in groupby(timeline, key=itemgetter(0)):
        item = items.get(item_id)
        if item is None:
            continue
        item_changes = changes.get(item_id) or [(RRP_KNOWN_SINCE, item.rrp_price)]
        breaches = _item_breaches(item, list(records), item_changes, current.get(item_id))
        found += [v for v in breaches if v.ended_at is None or v.ended_at >= since]
    found.sort(key=lambda v: (v.ended_at is not None, -v.started_at.timestamp(), v.name))
    return found


def attach_evidence(violations: list[RrpViolation], evidence: Iterable[tuple]) -> list:
    captured = defaultdict(list)
    for evidence_id, item_id, captured_at in evidence:
        captured[item_id].append((captured_at, evidence_id))

    def first_within(v: RrpViolation) -> int | None:
        for at, evidence_id in captured.get(v.item_id, ()):
            if at >= v.started_at and (v.ended_at is None or at < v.ended_at):
                return evidence_id
        return None

    return [replace(v, evidence_id=first_within(v)) for v in violations]
