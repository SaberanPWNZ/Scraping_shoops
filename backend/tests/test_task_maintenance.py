from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import settings
from app.services.task_maintenance import TaskMaintenance
from tests.fakes import FakeUow

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


@pytest.mark.asyncio
async def testTasksRunningLongerThanTheLimitAreFailed():
    uow = FakeUow()
    uow.tasks.fail_stale = AsyncMock(return_value=2)

    with patch.object(settings, "STALE_TASK_MINUTES", 60):
        closed = await TaskMaintenance(uow.factory(), clock=lambda: NOW).close_stale()

    assert closed == 2
    cutoff, message, completed_at = uow.tasks.fail_stale.await_args.args
    assert cutoff == NOW - timedelta(minutes=60)
    assert "60 хв" in message
    assert completed_at == NOW
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testZeroLimitDisablesClosingStaleTasks():
    uow = FakeUow()

    with patch.object(settings, "STALE_TASK_MINUTES", 0):
        assert await TaskMaintenance(uow.factory()).close_stale() == 0

    uow.tasks.fail_stale.assert_not_called()
