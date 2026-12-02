import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)


class PriceHistoryMaintenance:
    def __init__(self, uow_factory: Callable[[], UnitOfWork] = UnitOfWork):
        self._uow_factory = uow_factory

    async def purge_expired(self) -> int:
        days = settings.PRICE_HISTORY_RETENTION_DAYS
        if days <= 0:
            return 0
        async with self._uow_factory() as uow:
            removed = await uow.item_history.purge_before(datetime.now(UTC) - timedelta(days=days))
            await uow.commit()
        logger.info("price history purge: removed=%s older_than_days=%s", removed, days)
        return removed

    async def compact(self) -> int:
        async with self._uow_factory() as uow:
            removed = await uow.item_history.compact()
            await uow.commit()
        logger.info("price history compact: removed=%s", removed)
        return removed
