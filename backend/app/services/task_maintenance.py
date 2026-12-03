import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)


class TaskMaintenance:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork] = UnitOfWork,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self._uow_factory = uow_factory
        self._clock = clock

    async def close_stale(self) -> int:
        minutes = settings.STALE_TASK_MINUTES
        if minutes <= 0:
            return 0
        now = self._clock()
        async with self._uow_factory() as uow:
            closed = await uow.tasks.fail_stale(
                now - timedelta(minutes=minutes),
                f"Задача не завершилась за {minutes} хв і закрита автоматично",
                now,
            )
            await uow.commit()
        if closed:
            logger.warning("stale tasks: closed %s older than %s min", closed, minutes)
        return closed
