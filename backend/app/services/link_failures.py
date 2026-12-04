import logging
from datetime import UTC, datetime

from app.core.config import settings
from app.domain.link_health import PARSE_FAILURE
from app.services.link_context import build_link_context
from app.services.link_price_events import link_title
from app.services.notifications.events import LinkDisabled, LinkFailing
from app.services.scraping.errors import ScrapeEmptyError
from app.services.shop_parser_watch import ShopParserWatch

logger = logging.getLogger(__name__)

FAILURE_MESSAGES = {
    "transient": "Тимчасова помилка сайту",
    "blocked": "Сайт блокує запити",
    "not_found": "Сторінку не знайдено",
    "parse": "Сторінку завантажено, але товар не розпізнано",
    "unsafe": "Адресу заборонено: вона веде у внутрішню мережу",
}


class LinkFailureRecorder:
    def __init__(self, bus, parser_watch: ShopParserWatch):
        self._bus = bus
        self._parser_watch = parser_watch

    async def record(
        self,
        uow,
        link,
        reason: str,
        kind: str,
        count: bool = True,
        page: str | None = None,
    ) -> None:
        link.last_attempt_at = datetime.now(UTC)
        link.last_error = reason[:300]
        link.last_failure_kind = kind
        if count:
            link.consecutive_failures = (link.consecutive_failures or 0) + 1
        await uow.commit()

        parsing = kind == PARSE_FAILURE
        if count and parsing:
            await self._parser_watch.parse_failed(uow, link, reason, page)
        if (
            count
            and link.consecutive_failures == settings.LINK_FAILURE_ALERT_THRESHOLD
            and not (parsing and self._parser_watch.mutes_failure(link.partner_id))
        ):
            await self._bus.publish(
                LinkFailing(
                    link.partner_url,
                    reason,
                    link.consecutive_failures,
                    link_title(await build_link_context(uow, link)),
                )
            )

    async def empty(self, uow, link, failure, final_attempt: bool, page: str | None = None) -> str:
        kind = failure.kind.value if failure else "parse"
        detail = f" ({failure.detail})" if failure and failure.detail else ""
        reason = FAILURE_MESSAGES[kind] + detail
        logger.warning(
            "scrape_item_link: no data for link_id=%s url=%s: %s", link.id, link.partner_url, reason
        )

        if kind == "transient" and not final_attempt:
            await self.record(uow, link, reason, kind, count=False)
            raise ScrapeEmptyError(f"{reason}: {link.partner_url}")

        await self.record(uow, link, reason, kind, page=page)

        if (
            kind == "not_found"
            and link.consecutive_failures >= settings.LINK_NOT_FOUND_DISABLE_AFTER
        ):
            link.is_active = False
            await uow.commit()
            await self._bus.publish(
                LinkDisabled(
                    link.partner_url, detail, link_title(await build_link_context(uow, link))
                )
            )
        return kind
