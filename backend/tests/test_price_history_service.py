from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import settings
from app.services.price_history_service import PriceHistoryMaintenance
from tests.fakes import FakeUow


@pytest.mark.asyncio
async def testPurgeRemovesRecordsOlderThanRetention():
    uow = FakeUow()
    uow.item_history.purge_before = AsyncMock(return_value=7)

    with patch.object(settings, "PRICE_HISTORY_RETENTION_DAYS", 30):
        removed = await PriceHistoryMaintenance(uow.factory()).purge_expired()

    cutoff = uow.item_history.purge_before.call_args.args[0]
    assert removed == 7
    assert abs(cutoff - (datetime.now(UTC) - timedelta(days=30))) < timedelta(minutes=1)
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testPurgeIsDisabledWithZeroRetention():
    uow = FakeUow()

    with patch.object(settings, "PRICE_HISTORY_RETENTION_DAYS", 0):
        assert await PriceHistoryMaintenance(uow.factory()).purge_expired() == 0

    uow.item_history.purge_before.assert_not_called()


@pytest.mark.asyncio
async def testCompactCommitsRemovedDuplicates():
    uow = FakeUow()
    uow.item_history.compact = AsyncMock(return_value=42)

    assert await PriceHistoryMaintenance(uow.factory()).compact() == 42
    uow.commit.assert_awaited_once()
