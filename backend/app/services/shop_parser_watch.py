import gzip
import logging
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.core import redis as redis_client
from app.core.config import settings
from app.domain.link_health import shop_parser_broken
from app.domain.models.scrape_sample import ScrapeSample
from app.services.notifications.events import ShopParserBroken, ShopParserRecovered

logger = logging.getLogger(__name__)


class ParserAlertState(Protocol):
    def is_broken(self, partner_id: int) -> bool: ...

    def mark_broken(self, partner_id: int) -> bool: ...

    def mark_recovered(self, partner_id: int) -> bool: ...

    def recently_recovered(self, partner_id: int) -> bool: ...


class RedisParserAlertState:
    def _keys(self, partner_id: int) -> tuple[str, str, str]:
        base = f"shop_parser:{partner_id}"
        return f"{base}:broken", f"{base}:alerted", f"{base}:recovered"

    def _run(self, action, default):
        try:
            r = redis_client.get_redis()
            try:
                return action(r)
            finally:
                r.close()
        except Exception as exc:
            logger.warning("shop parser state: redis unavailable: %s", exc)
            return default

    def is_broken(self, partner_id: int) -> bool:
        broken, _, _ = self._keys(partner_id)
        return self._run(lambda r: r.get(broken) is not None, False)

    def recently_recovered(self, partner_id: int) -> bool:
        _, _, recovered = self._keys(partner_id)
        return self._run(lambda r: r.get(recovered) is not None, False)

    def mark_broken(self, partner_id: int) -> bool:
        broken, alerted, recovered = self._keys(partner_id)
        cooldown = settings.SHOP_PARSER_ALERT_COOLDOWN_HOURS * 3600

        def action(r) -> bool:
            r.set(broken, 1)
            r.delete(recovered)
            return bool(r.set(alerted, 1, nx=True, ex=cooldown))

        return self._run(action, False)

    def mark_recovered(self, partner_id: int) -> bool:
        broken, alerted, recovered = self._keys(partner_id)
        quiet = settings.SHOP_PARSER_RECOVERY_QUIET_HOURS * 3600

        def action(r) -> bool:
            was_broken = bool(r.delete(broken))
            r.delete(alerted)
            if was_broken:
                r.set(recovered, 1, ex=quiet)
            return was_broken

        return self._run(action, False)


def clip_page(page: str | None) -> bytes | None:
    if not page:
        return None
    return page.encode("utf-8", errors="replace")[: settings.SCRAPE_SAMPLE_MAX_KB * 1024]


class ShopParserWatch:
    def __init__(self, bus, state: ParserAlertState | None = None):
        self._bus = bus
        self._state = state or RedisParserAlertState()

    def mutes_failure(self, partner_id: int) -> bool:
        return self._state.is_broken(partner_id)

    def mutes_recovery(self, partner_id: int) -> bool:
        return self._state.is_broken(partner_id) or self._state.recently_recovered(partner_id)

    async def parse_failed(self, uow, link, reason: str, page: str | None) -> None:
        content = clip_page(page)
        await self._keep_sample(uow, link, reason, content)
        total, failing = await uow.links.parser_health(link.partner_id)
        if not shop_parser_broken(total, failing) or not self._state.mark_broken(link.partner_id):
            return
        partner = await uow.partners.get_by_id(link.partner_id)
        logger.warning("shop parser broken: %s (%s of %s links)", partner.name, failing, total)
        await self._bus.publish(
            ShopParserBroken(
                shop=partner.name,
                slug=partner.slug,
                failing=failing,
                total=total,
                url=link.partner_url,
                reason=reason,
                page=content,
            )
        )

    async def succeeded(self, uow, link) -> None:
        if not self._state.is_broken(link.partner_id):
            return
        total, failing = await uow.links.parser_health(link.partner_id)
        if shop_parser_broken(total, failing) or not self._state.mark_recovered(link.partner_id):
            return
        partner = await uow.partners.get_by_id(link.partner_id)
        logger.info("shop parser recovered: %s", partner.name)
        await self._bus.publish(ShopParserRecovered(partner.name))

    async def _keep_sample(self, uow, link, reason: str, content: bytes | None) -> None:
        if not content:
            return
        latest = await uow.scrape_samples.latest_at(link.partner_id)
        interval = timedelta(minutes=settings.SCRAPE_SAMPLE_INTERVAL_MINUTES)
        if latest is not None and datetime.now(UTC) - latest < interval:
            return
        uow.scrape_samples.add(
            ScrapeSample(
                partner_id=link.partner_id,
                link_id=link.id,
                url=link.partner_url[:500],
                reason=reason[:300],
                page_gz=gzip.compress(content),
                page_size=len(content),
            )
        )
        await uow.commit()
        await uow.scrape_samples.prune(link.partner_id, settings.SCRAPE_SAMPLES_PER_SHOP)
        await uow.commit()
