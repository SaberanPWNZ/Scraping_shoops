import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from html import escape as _esc

from app.core.config import settings
from app.domain.link_health import summarize_shop_health
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.notifications import telegram
from app.services.scrape_quality import summarize_extraction_quality
from app.services.scraping.factory import default_scraper

logger = logging.getLogger(__name__)

Sender = Callable[[str], Awaitable[None]]


class ReportService:
    def __init__(
        self,
        send_admins: Sender = telegram.send_admins,
        send_channel: Sender = telegram.send_channel,
        scraper_factory: Callable = default_scraper,
        uow_factory: Callable[[], UnitOfWork] = UnitOfWork,
    ):
        self._send_admins = send_admins
        self._send_channel = send_channel
        self._scraper_factory = scraper_factory
        self._uow_factory = uow_factory

    async def check_canary_urls(self) -> list:
        problems = []
        for url in settings.scrape_canary_urls:
            scraper = self._scraper_factory()
            try:
                scraped = await scraper.scrape(url)
            except Exception as exc:
                problems.append(f"• {_esc(url)}\n  помилка: {_esc(str(exc))}")
                continue
            if not scraped:
                failure = scraper.last_failure
                detail = failure.detail if failure else "немає даних"
                problems.append(f"• {_esc(url)}\n  {_esc(detail)}")
            elif scraped.price is None and scraped.availability == "in_stock":
                problems.append(f"• {_esc(url)}\n  ціну не знайдено")
        return problems

    async def shop_health(self) -> None:
        async with self._uow_factory() as uow:
            rows = await uow.links.active_with_partner_name()
            price_rows = await uow.prices.with_rrp_by_shop()
        links_by_shop = defaultdict(list)
        for link, partner_name in rows:
            links_by_shop[partner_name].append(link)

        shop_problems = summarize_shop_health(links_by_shop)
        quality_problems = summarize_extraction_quality(links_by_shop, price_rows)
        canary_problems = await self.check_canary_urls()
        if not shop_problems and not quality_problems and not canary_problems:
            logger.info("shop health report: all shops OK")
            return

        parts = ["🩺 <b>Стан парсингу магазинів</b>"]
        if shop_problems:
            parts.append(
                "\nМагазини, де більшість прив'язок не оновлюється (можливо, змінилась верстка):"
            )
            for p in shop_problems:
                parts.append(
                    f"• <b>{_esc(p['shop'])}</b>: {p['bad']} з {p['total']} ({p['ratio']:.0%})"
                )
        if quality_problems:
            parts.append(
                "\nСторінки розбираються, але дані підозрілі (можливо, змінилась верстка):"
            )
            for p in quality_problems:
                parts.append(
                    f"• <b>{_esc(p['shop'])}</b>: " + "; ".join(_esc(s) for s in p["signs"])
                )
        if canary_problems:
            parts.append("\nКонтрольні сторінки не розпізнано:")
            parts.extend(canary_problems)
        await self._send_admins("\n".join(parts))

    async def dumping(self) -> None:
        async with self._uow_factory() as uow:
            dumping_rows = await uow.prices.dumping(by_article=True)
            avail_rows = await uow.prices.availability_mismatches(by_article=True)

        if not dumping_rows and not avail_rows:
            return

        lines = []

        if dumping_rows:
            lines.append("🔴 <b>Демпінг</b>")
            for row in dumping_rows:
                below = row.wholesale_price is not None and row.price < row.wholesale_price
                lines.append(
                    f"  {'⛔ ' if below else ''}{_esc(str(row.article))} — "
                    f"<b>{_esc(row.partner_name)}</b>: {row.price} ₴ (РРЦ {row.rrp_price} ₴"
                    + (f", партнерська {row.wholesale_price} ₴" if below else "")
                    + ")"
                )
            if any(
                r.wholesale_price is not None and r.price < r.wholesale_price for r in dumping_rows
            ):
                lines.append("  ⛔ — ціна нижча за партнерську")

        if avail_rows:
            if lines:
                lines.append("")
            lines.append("⚠️ <b>Некоректна наявність</b>")
            for row in avail_rows:
                lines.append(f"  {_esc(str(row.article))} — <b>{_esc(row.partner_name)}</b>")

        for chunk in _chunks(lines, _TELEGRAM_MAX_LEN):
            await self._send_channel(chunk)


_TELEGRAM_MAX_LEN = 4000


def _chunks(lines: list, max_len: int) -> list:
    """Join lines into messages no longer than max_len, splitting only between lines."""
    chunks = []
    current = ""
    for line in lines:
        if len(current) + len(line) + 1 > max_len:
            chunks.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)
    return chunks
