import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.notifications import telegram
from app.services.notifications.text import chunk_lines
from app.services.partner_report import PartnerReportService
from app.services.rrp_violations import RrpViolation

logger = logging.getLogger(__name__)

REPORT_PERIOD = timedelta(days=7)


@dataclass(frozen=True)
class PartnerWeek:
    name: str
    violations: list[RrpViolation]

    @property
    def ongoing(self) -> int:
        return sum(v.ended_at is None for v in self.violations)

    @property
    def worst(self) -> RrpViolation | None:
        return min(self.violations, key=lambda v: v.max_deviation_pct, default=None)


def violations_word(count: int) -> str:
    if count % 10 == 1 and count % 100 != 11:
        return "порушення"
    if 2 <= count % 10 <= 4 and not 12 <= count % 100 <= 14:
        return "порушення"
    return "порушень"


def _partner_line(week: PartnerWeek) -> str:
    count = len(week.violations)
    parts = [f"<b>{escape(week.name)}</b>: {count} {violations_word(count)}"]
    if week.ongoing:
        parts.append(f"тривають {week.ongoing}")
    worst = week.worst
    deviation = f"{worst.max_deviation_pct:+.1f}".replace("-", "−")
    parts.append(f"найглибше {deviation}% {escape(worst.name)}")
    return " · ".join(parts)


def render_weekly_report(weeks: list[PartnerWeek], since: datetime, now: datetime) -> list[str]:
    if not weeks:
        return []
    zone = ZoneInfo(settings.TIMEZONE)
    period = f"{since.astimezone(zone):%d.%m}–{now.astimezone(zone):%d.%m}"
    lines = [f"📉 <b>Порушення РРЦ за тиждень</b> · {period}"]
    breached = sorted(
        (w for w in weeks if w.violations), key=lambda w: (-len(w.violations), w.name.casefold())
    )
    clean = sorted((w.name for w in weeks if not w.violations), key=str.casefold)
    lines += [_partner_line(w) for w in breached]
    if not breached:
        lines.append("Жоден партнер не опускав ціну нижче РРЦ.")
    elif clean:
        lines.append("✅ Без порушень: " + ", ".join(escape(name) for name in clean))
    return chunk_lines(lines)


class WeeklyRrpReport:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork] = UnitOfWork,
        send: Callable[[str], Awaitable[bool]] = telegram.send_channel,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self._uow_factory = uow_factory
        self._send = send
        self._clock = clock

    async def collect(self, since: datetime) -> list[PartnerWeek]:
        weeks = []
        async with self._uow_factory() as uow:
            service = PartnerReportService(uow)
            for partner in await uow.partners.get_active_partners():
                rows = await uow.links.active_for_partner(partner.id)
                if rows:
                    violations = await service.violations(partner.id, rows, since)
                    weeks.append(PartnerWeek(partner.name, violations))
        return weeks

    async def send(self) -> int:
        now = self._clock()
        since = now - REPORT_PERIOD
        messages = render_weekly_report(await self.collect(since), since, now)
        sent = 0
        for message in messages:
            sent += bool(await self._send(message))
        logger.info("weekly RRP report: %d of %d messages sent", sent, len(messages))
        return sent
