"""Daily Telegram reports: shop health and dumping."""

import logging
from collections import defaultdict
from html import escape as _esc
from typing import Awaitable, Callable

from app.core.config import settings
from app.services.notifications import telegram
from app.services.scraping.factory import default_scraper

logger = logging.getLogger(__name__)

Sender = Callable[[str], Awaitable[None]]


class ReportService:
    def __init__(
        self,
        send_admins: Sender = telegram.send_admins,
        send_channel: Sender = telegram.send_channel,
        scraper_factory: Callable = default_scraper,
    ):
        self._send_admins = send_admins
        self._send_channel = send_channel
        self._scraper_factory = scraper_factory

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
        from sqlalchemy import select

        from app.core.database import AsyncSessionLocal
        from app.domain.models.item import ItemPartnerLink
        from app.domain.models.partner import Partner
        from app.services.link_health import summarize_shop_health

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ItemPartnerLink, Partner.name)
                .join(Partner, Partner.id == ItemPartnerLink.partner_id)
                .where(ItemPartnerLink.is_active.is_(True))
            )
            links_by_shop = defaultdict(list)
            for link, partner_name in result.all():
                links_by_shop[partner_name].append(link)

        shop_problems = summarize_shop_health(links_by_shop)
        canary_problems = await self.check_canary_urls()
        if not shop_problems and not canary_problems:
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
        if canary_problems:
            parts.append("\nКонтрольні сторінки не розпізнано:")
            parts.extend(canary_problems)
        await self._send_admins("\n".join(parts))

    async def dumping(self) -> None:
        from sqlalchemy import select, and_
        from app.core.database import AsyncSessionLocal
        from app.domain.models.item import Item, ItemPrice
        from app.domain.models.partner import Partner

        async with AsyncSessionLocal() as db:
            dumping_result = await db.execute(
                select(Item.article, Item.rrp_price, ItemPrice.price, Partner.name)
                .join(ItemPrice, ItemPrice.item_id == Item.id)
                .join(Partner, Partner.id == ItemPrice.partner_id)
                .where(
                    and_(
                        Item.rrp_price.isnot(None),
                        ItemPrice.price < Item.rrp_price,
                        ItemPrice.is_available.is_(True),
                    )
                )
                .order_by(Item.article, Partner.name)
            )
            dumping_rows = dumping_result.all()

            avail_result = await db.execute(
                select(Item.article, Partner.name)
                .join(ItemPrice, ItemPrice.item_id == Item.id)
                .join(Partner, Partner.id == ItemPrice.partner_id)
                .where(
                    and_(
                        ItemPrice.is_available.is_(True),
                        Item.status.notin_(["у наявності"]),
                        Item.status.isnot(None),
                    )
                )
                .order_by(Item.article, Partner.name)
            )
            avail_rows = avail_result.all()

        if not dumping_rows and not avail_rows:
            return

        lines = []

        if dumping_rows:
            lines.append("🔴 <b>Демпінг</b>")
            for article, rrp, price, partner_name in dumping_rows:
                lines.append(
                    f"  {_esc(str(article))} — <b>{_esc(partner_name)}</b>: {price} ₴ (РРЦ {rrp} ₴)"
                )

        if avail_rows:
            if lines:
                lines.append("")
            lines.append("⚠️ <b>Некоректна наявність</b>")
            for article, partner_name in avail_rows:
                lines.append(f"  {_esc(str(article))} — <b>{_esc(partner_name)}</b>")

        MAX_LEN = 4000
        msg = "\n".join(lines)
        if len(msg) > MAX_LEN:
            chunks = []
            current = ""
            for line in lines:
                if len(current) + len(line) + 1 > MAX_LEN:
                    chunks.append(current)
                    current = line
                else:
                    current = f"{current}\n{line}" if current else line
            if current:
                chunks.append(current)
            for chunk in chunks:
                await self._send_channel(chunk)
        else:
            await self._send_channel(msg)
