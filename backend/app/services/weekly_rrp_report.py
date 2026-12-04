import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.festive import festive_season, new_year_greeting
from app.services.festive_card import CardGift, render_card
from app.services.notifications import telegram
from app.services.notifications.text import chunk_lines, plural_uk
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
    return plural_uk(count, ("порушення", "порушення", "порушень"))


def _partner_line(week: PartnerWeek, festive: bool) -> str:
    count = len(week.violations)
    gift = "🎁 " if festive else ""
    parts = [f"{gift}<b>{escape(week.name)}</b>: {count} {violations_word(count)}"]
    if week.ongoing:
        parts.append(f"тривають {week.ongoing}")
    worst = week.worst
    deviation = f"{worst.max_deviation_pct:+.1f}".replace("-", "−")
    parts.append(f"найглибше {deviation}% {escape(worst.name)}")
    return " · ".join(parts)


def report_period(since: datetime, now: datetime) -> str:
    zone = ZoneInfo(settings.TIMEZONE)
    return f"{since.astimezone(zone):%d.%m}–{now.astimezone(zone):%d.%m}"


def breached_partners(weeks: list[PartnerWeek]) -> list[PartnerWeek]:
    return sorted(
        (w for w in weeks if w.violations), key=lambda w: (-len(w.violations), w.name.casefold())
    )


def render_weekly_report(
    weeks: list[PartnerWeek], since: datetime, now: datetime, festive: bool = False
) -> list[str]:
    if not weeks:
        return []
    icon = "🎄" if festive else "📉"
    lines = [f"{icon} <b>Порушення РРЦ за тиждень</b> · {report_period(since, now)}"]
    breached = breached_partners(weeks)
    clean = sorted((w.name for w in weeks if not w.violations), key=str.casefold)
    lines += [_partner_line(w, festive) for w in breached]
    if not breached:
        lines.append("Жоден партнер не опускав ціну нижче РРЦ.")
    elif clean:
        lines.append("✅ Без порушень: " + ", ".join(escape(name) for name in clean))
    if festive:
        greeting = new_year_greeting(now.astimezone(ZoneInfo(settings.TIMEZONE)).date())
        lines.append(f"🎅 {greeting}")
    return chunk_lines(lines)


class WeeklyRrpReport:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork] = UnitOfWork,
        send: Callable[[str], Awaitable[bool]] = telegram.send_channel,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        send_photo: Callable[[str, bytes], Awaitable[bool]] = telegram.send_channel_photo,
    ):
        self._uow_factory = uow_factory
        self._send = send
        self._clock = clock
        self._send_photo = send_photo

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

    async def send_card(self, weeks: list[PartnerWeek], since: datetime, now: datetime) -> bool:
        gifts = [CardGift(w.name, len(w.violations)) for w in breached_partners(weeks)]
        period = report_period(since, now)
        greeting = new_year_greeting(now.astimezone(ZoneInfo(settings.TIMEZONE)).date())
        try:
            card = await asyncio.to_thread(render_card, gifts, period, greeting)
        except Exception as exc:
            logger.warning("weekly RRP report: greeting card not rendered: %s", exc)
            return False
        return await self._send_photo(f"🎄 Порушення РРЦ за тиждень · {period}", card)

    async def send(self) -> int:
        now = self._clock()
        since = now - REPORT_PERIOD
        weeks = await self.collect(since)
        local_day = now.astimezone(ZoneInfo(settings.TIMEZONE)).date()
        festive = festive_season(settings.FESTIVE_THEME, local_day)
        messages = render_weekly_report(weeks, since, now, festive)
        if festive and messages:
            await self.send_card(weeks, since, now)
        sent = 0
        for message in messages:
            sent += bool(await self._send(message))
        logger.info("weekly RRP report: %d of %d messages sent", sent, len(messages))
        return sent
