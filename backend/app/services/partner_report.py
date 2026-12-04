import builtins
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import NotFoundError
from app.services.rrp_violations import RrpViolation, attach_evidence, rrp_violations

MAX_WEEKS = 52


@dataclass(frozen=True)
class DumpingItem:
    item_id: int
    article: str | None
    name: str
    price: Decimal
    rrp: Decimal
    deviation_pct: float
    wholesale: Decimal | None
    below_wholesale: bool
    url: str


@dataclass(frozen=True)
class WeekStat:
    week_start: date
    observed: int
    below_rrp: int


@dataclass
class PartnerReport:
    partner_id: int
    name: str
    slug: str
    generated_at: datetime
    links: int = 0
    in_stock: int = 0
    out_of_stock: int = 0
    no_price: int = 0
    with_rrp: int = 0
    below_rrp: int = 0
    at_rrp: int = 0
    above_rrp: int = 0
    below_wholesale: int = 0
    failing_links: int = 0
    avg_deviation_pct: float | None = None
    dumping: list[DumpingItem] = field(default_factory=list)
    weeks: list[WeekStat] = field(default_factory=list)
    violations: list[RrpViolation] = field(default_factory=list)


def deviation_pct(price: Decimal, rrp: Decimal) -> float:
    return round(float((price - rrp) / rrp * 100), 1)


def summarize(report: PartnerReport, rows, failure_threshold: int) -> PartnerReport:
    deviations = []
    for link, item, item_price in rows:
        report.links += 1
        if (link.consecutive_failures or 0) >= failure_threshold:
            report.failing_links += 1
        if item_price is None or item_price.price is None:
            report.no_price += 1
            continue
        if not item_price.is_available:
            report.out_of_stock += 1
            continue
        report.in_stock += 1
        price, rrp = item_price.price, item.rrp_price
        if not rrp:
            continue
        report.with_rrp += 1
        deviations.append(deviation_pct(price, rrp))
        if price > rrp:
            report.above_rrp += 1
        elif price == rrp:
            report.at_rrp += 1
        else:
            report.below_rrp += 1
            wholesale = item.wholesale_price
            below_wholesale = bool(wholesale) and price < wholesale
            report.below_wholesale += below_wholesale
            report.dumping.append(
                DumpingItem(
                    item_id=item.id,
                    article=item.article,
                    name=item.name,
                    price=price,
                    rrp=rrp,
                    deviation_pct=deviation_pct(price, rrp),
                    wholesale=wholesale,
                    below_wholesale=below_wholesale,
                    url=link.partner_url,
                )
            )
    report.dumping.sort(key=lambda d: (d.deviation_pct, d.name))
    if deviations:
        report.avg_deviation_pct = round(sum(deviations) / len(deviations), 1)
    return report


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def fill_weeks(rows, first: date, last: date) -> builtins.list[WeekStat]:
    found = {
        (week.date() if isinstance(week, datetime) else week): (observed, below)
        for week, observed, below in rows
    }
    weeks = []
    current = first
    while current <= last:
        observed, below = found.get(current, (0, 0))
        weeks.append(WeekStat(current, observed, below))
        current += timedelta(days=7)
    return weeks


class PartnerReportService:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def build(self, slug: str, weeks: int = 12) -> PartnerReport:
        partner = await self._uow.partners.get_by_slug(slug)
        if not partner:
            raise NotFoundError("Partner not found")
        now = datetime.now(UTC)
        report = PartnerReport(partner.id, partner.name, partner.slug, now)
        rows = await self._uow.links.active_for_partner(partner.id)
        summarize(report, rows, settings.LINK_FAILURE_ALERT_THRESHOLD)

        weeks = max(1, min(weeks, MAX_WEEKS))
        last = week_start(now.date())
        first = last - timedelta(weeks=weeks - 1)
        since = datetime.combine(first, datetime.min.time(), tzinfo=UTC)
        breaches = await self._uow.item_history.weekly_rrp_breaches(partner.id, since)
        report.weeks = fill_weeks(breaches, first, last)
        report.violations = await self.violations(partner.id, rows, since)
        return report

    async def violations(self, partner_id: int, rows, since: datetime) -> list[RrpViolation]:
        timeline = await self._uow.item_history.partner_timeline(partner_id, since)
        items = {item.id: item for _, item, _ in rows}
        current = {item.id: price for _, item, price in rows}
        rrp_history = await self._uow.items.rrp_history(items.keys())
        violations = rrp_violations(timeline, rrp_history, items, current, since)
        if not violations:
            return violations
        first = min(v.started_at for v in violations)
        evidence = await self._uow.evidence.for_partner(partner_id, first)
        return attach_evidence(violations, evidence)
