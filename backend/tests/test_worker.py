from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.config import settings
from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications import telegram
from app.services.notifications.bus import EventBus
from app.services.scrape_progress import RefreshState
from app.services.scraping.models import FailureKind, FetchFailure, ScrapedProduct
from app.tasks.worker import ScrapeEmptyError
from tests.fakes import FakeScraper, FakeUow
from tests.test_price_guard import FakeRedis


@pytest.fixture(autouse=True)
def fakeRedis():
    fake = FakeRedis()
    with patch("app.core.redis.get_redis", return_value=fake):
        yield fake


def _makeLink(url="https://shop.com/product", item_id=1, partner_id=2):
    return SimpleNamespace(
        id=1,
        partner_url=url,
        is_active=True,
        item_id=item_id,
        partner_id=partner_id,
        partner_article="ART-001",
        consecutive_failures=0,
        last_error=None,
        last_failure_kind=None,
        last_success_at=None,
        last_attempt_at=None,
        pending_available=None,
        pending_available_count=0,
        last_change_at=None,
    )


def _uowWith(link, price=None, item_name="Test Item", partner_name="Shop", rrp=None):
    uow = FakeUow()
    item = SimpleNamespace(id=link.item_id, name=item_name, rrp_price=rrp)
    partner = SimpleNamespace(id=link.partner_id, name=partner_name)
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.items.get_by_id = AsyncMock(return_value=item)
    uow.partners.get_by_id = AsyncMock(return_value=partner)
    uow.prices.get_by_item_and_partner = AsyncMock(return_value=price)
    return uow


async def _run(uow, scraper, final_attempt=True):
    bus = EventBus()
    telegram.register(bus)
    service = LinkScrapeService(bus, scraper_factory=lambda: scraper, uow_factory=uow.factory())
    with (
        patch.object(telegram, "send_admins", new_callable=AsyncMock) as admins,
        patch.object(telegram, "send_channel", new_callable=AsyncMock) as channel,
    ):
        await service.run(1, final_attempt=final_attempt)
    return admins, channel


def _scraped(price, availability="in_stock"):
    return ScrapedProduct(title="Product", price=price, availability=availability)


@pytest.mark.asyncio
async def testScrapeLinkUpdatesExistingItemPrice():
    link = _makeLink()
    existing = SimpleNamespace(price=Decimal("500"), is_available=True, last_checked=None)
    uow = _uowWith(link, existing)

    await _run(uow, FakeScraper(_scraped(900.0)))

    assert existing.price == Decimal("900")
    assert existing.is_available is True
    assert link.last_change_at == link.last_success_at
    uow.commit.assert_awaited_once()
    assert uow.item_history.add.call_args.args[0].price == Decimal("900")


@pytest.mark.asyncio
async def testScrapeLinkSkipsHistoryWhenNothingChangedRecently():
    link = _makeLink()
    existing = SimpleNamespace(price=Decimal("900"), is_available=True, last_checked=None)
    uow = _uowWith(link, existing)
    uow.item_history.last_recorded_at = AsyncMock(return_value=datetime.now(UTC))

    await _run(uow, FakeScraper(_scraped(900.0)))

    uow.item_history.add.assert_not_called()
    assert link.last_change_at is None
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkRecordsDailyHeartbeatForUnchangedPrice():
    existing = SimpleNamespace(price=Decimal("900"), is_available=True, last_checked=None)
    uow = _uowWith(_makeLink(), existing)
    stale = datetime.now(UTC) - timedelta(hours=settings.PRICE_HISTORY_HEARTBEAT_HOURS + 1)
    uow.item_history.last_recorded_at = AsyncMock(return_value=stale)

    await _run(uow, FakeScraper(_scraped(900.0)))

    assert uow.item_history.add.call_args.args[0].price == Decimal("900")


@pytest.mark.asyncio
async def testScrapeLinkRecordsHistoryWhenAvailabilityChanges():
    link = _makeLink()
    link.pending_available, link.pending_available_count = False, 1
    existing = SimpleNamespace(price=Decimal("900"), is_available=True, last_checked=None)
    uow = _uowWith(link, existing)
    uow.item_history.last_recorded_at = AsyncMock(return_value=datetime.now(UTC))

    with patch.object(settings, "AVAILABILITY_CONFIRM_SCRAPES", 2):
        await _run(uow, FakeScraper(_scraped(900.0, availability="out_of_stock")))

    assert uow.item_history.add.call_args.args[0].is_available is False


@pytest.mark.asyncio
async def testScrapeLinkCreatesNewItemPrice():
    uow = _uowWith(_makeLink(), price=None)

    await _run(uow, FakeScraper(_scraped(1200.0)))

    uow.prices.upsert.assert_awaited_once_with(1, 2, Decimal("1200"), True)
    uow.prices.add.assert_not_called()
    uow.commit.assert_awaited_once()


def _failing(kind, detail="HTTP 500"):
    return FakeScraper(failure=FetchFailure(kind, detail, None) if kind else None)


@pytest.mark.asyncio
async def testScrapeLinkTransientErrorRetriesWithoutCountingFailure():
    link = _makeLink()
    with pytest.raises(ScrapeEmptyError):
        await _run(_uowWith(link), _failing(FailureKind.TRANSIENT), final_attempt=False)

    assert link.consecutive_failures == 0
    assert "Тимчасова" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkTransientErrorOnFinalAttemptCountsFailure():
    link = _makeLink()
    uow = _uowWith(link)

    await _run(uow, _failing(FailureKind.TRANSIENT), final_attempt=True)

    assert link.consecutive_failures == 1
    uow.commit.assert_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind_name", ["BLOCKED", "PARSE"])
async def testScrapeLinkPermanentErrorsAreNotRetried(kind_name):
    link = _makeLink()
    await _run(_uowWith(link), _failing(FailureKind[kind_name], "HTTP 403"), final_attempt=False)

    assert link.consecutive_failures == 1
    assert link.is_active is True


@pytest.mark.asyncio
async def testScrapeLinkNoFailureInfoTreatedAsParseError():
    link = _makeLink()
    await _run(_uowWith(link), _failing(None), final_attempt=False)

    assert link.consecutive_failures == 1
    assert "не розпізнано" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkNotFoundTwiceDisablesLink():
    link = _makeLink()
    admins, _ = await _run(_uowWith(link), _failing(FailureKind.NOT_FOUND, "HTTP 404"))
    assert link.is_active is True
    admins.assert_not_awaited()

    admins, _ = await _run(_uowWith(link), _failing(FailureKind.NOT_FOUND, "HTTP 404"))
    assert link.is_active is False
    assert admins.await_args.args[0] == "🗑 Shop · Test Item: вимкнено, сторінки немає"


@pytest.mark.asyncio
async def testScrapeLinkExceptionRecordsFailureWithoutAlert():
    link = _makeLink()
    uow = _uowWith(link)

    admins, _ = await _run(uow, FakeScraper(error=ConnectionError("timeout")))

    uow.commit.assert_awaited_once()
    admins.assert_not_awaited()
    assert link.consecutive_failures == 1
    assert "timeout" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkAlertsOnceAtFailureThreshold():
    link = _makeLink()
    link.consecutive_failures = 2
    scraper = FakeScraper(error=ConnectionError("timeout"))

    first, _ = await _run(_uowWith(link), scraper)
    second, _ = await _run(_uowWith(link), scraper)

    assert link.consecutive_failures == 4
    first.assert_awaited_once()
    assert first.await_args.args[0] == (
        "🔴 Shop · Test Item: не оновлюється ×3, Помилка парсингу: timeout"
    )
    second.assert_not_awaited()


@pytest.mark.asyncio
async def testScrapeLinkPriceChangeSendsTelegram():
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)
    uow = _uowWith(_makeLink(), existing, rrp=Decimal("1000"))

    _, channel = await _run(uow, FakeScraper(_scraped(800.0)))

    channel.assert_awaited()


@pytest.mark.asyncio
async def testScrapeLinkInStockWithoutPriceKeepsRecord():
    link = _makeLink()
    uow = _uowWith(link)

    admins, _ = await _run(uow, FakeScraper(_scraped(None)))

    admins.assert_not_awaited()
    uow.prices.get_by_item_and_partner.assert_not_awaited()
    uow.commit.assert_awaited_once()
    assert link.consecutive_failures == 1
    assert link.last_error == "Ціну не знайдено на сторінці"
    assert link.last_success_at is None


@pytest.mark.asyncio
async def testScrapeLinkSuccessResetsFailuresAndNotifiesRecovery():
    link = _makeLink()
    link.consecutive_failures = 5
    link.last_error = "Ціну не знайдено на сторінці"
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)

    admins, _ = await _run(_uowWith(link, existing), FakeScraper(_scraped(1000.0)))

    assert link.consecutive_failures == 0
    assert link.last_error is None
    assert link.last_success_at is not None
    assert admins.await_args.args[0] == "✅ Shop · Test Item: знову оновлюється"


@pytest.mark.asyncio
async def testScrapeLinkSuspiciousPriceWaitsForConfirmation():
    existing = SimpleNamespace(price=Decimal("12999"), is_available=True, last_checked=None)
    scraper = FakeScraper(_scraped(1083.0))

    uow = _uowWith(_makeLink(), existing)
    admins, _ = await _run(uow, scraper)
    assert existing.price == Decimal("12999")
    uow.commit.assert_awaited_once()
    admins.assert_awaited_once()

    uow = _uowWith(_makeLink(), existing)
    await _run(uow, scraper)
    assert existing.price == Decimal("1083")
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkInvalidPriceRejected():
    link = _makeLink()
    existing = SimpleNamespace(price=Decimal("12999"), is_available=True, last_checked=None)

    admins, _ = await _run(_uowWith(link, existing), FakeScraper(_scraped(1499912999.0)))

    assert existing.price == Decimal("12999")
    assert admins.await_args.args[0].startswith("❗ Shop · Test Item: некоректна ціна ")
    assert link.consecutive_failures == 1


@pytest.mark.asyncio
async def testTelegramMessageEscapesShopProvidedText():
    link = _makeLink(url='https://shop.com/p?a=1&b="x"')
    link.partner_article = "<i>ART</i>"
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)
    uow = _uowWith(
        link,
        existing,
        item_name='<a href="https://phish.example">Підтвердити</a>',
        partner_name="Shop & Co",
    )

    _, channel = await _run(uow, FakeScraper(_scraped(900.0)))

    text = channel.await_args.args[0]
    assert '<a href="https://phish.example">' not in text
    assert "&lt;a href=" in text and "Shop &amp; Co" in text
    assert "<a " not in text and "shop.com" not in text


@pytest.mark.asyncio
async def testInactiveOrMissingLinkIsSkipped():
    scraper = FakeScraper(_scraped(1.0))
    for link in (None, SimpleNamespace(is_active=False)):
        uow = FakeUow()
        uow.links.get_by_id = AsyncMock(return_value=link)
        await _run(uow, scraper)
    assert scraper.urls == []


def testScrapeLinkRateLimitedIsRequeuedWithoutFailure():
    from app.services.scraping.rate_limiter import DomainRateLimitedError
    from app.tasks.worker import scrape_item_link

    def rate_limited(coroutine):
        coroutine.close()
        raise DomainRateLimitedError("busy")

    with (
        patch("app.tasks.worker.ScrapeProgress") as progress,
        patch("app.tasks.worker.asyncio.run", side_effect=rate_limited),
        patch.object(scrape_item_link, "apply_async") as mock_requeue,
        patch.object(scrape_item_link, "retry") as mock_retry,
    ):
        progress.return_value.is_abandoned.return_value = False
        scrape_item_link.run(7, run_id="run-1")

    mock_requeue.assert_called_once()
    assert mock_requeue.call_args.kwargs["args"] == [7]
    assert mock_requeue.call_args.kwargs["kwargs"] == {"run_id": "run-1"}
    mock_retry.assert_not_called()
    progress.return_value.increment.assert_not_called()


def testScrapeLinkOfAResetRunIsDropped():
    from app.tasks.worker import scrape_item_link

    with (
        patch("app.tasks.worker.ScrapeProgress") as progress,
        patch("app.tasks.worker.asyncio.run") as mock_run,
    ):
        progress.return_value.is_abandoned.return_value = True
        scrape_item_link.run(7, run_id="run-1")

    progress.return_value.is_abandoned.assert_called_once_with("run-1")
    mock_run.assert_not_called()
    progress.return_value.increment.assert_not_called()


@pytest.mark.asyncio
async def testRefreshAllQueuesEveryActiveLinkInOneRun():
    from app.services.refresh_service import RefreshAllService

    uow = FakeUow()
    uow.links.due_ids_and_urls = AsyncMock(
        return_value=[(10, "https://shop.com/a"), (11, "https://other.ua/b")]
    )
    queue = MagicMock()
    progress = MagicMock(
        start=MagicMock(return_value="run-9"),
        refresh_progress=MagicMock(return_value=RefreshState(5, 5, queueing=True)),
    )

    await RefreshAllService(queue, progress, uow_factory=uow.factory()).run()

    assert sorted(c.args for c in queue.link.call_args_list) == [(10,), (11,)]
    progress.start.assert_called_once_with(2, scheduled_refresh=True)
    for call in queue.link.call_args_list:
        assert call.kwargs["run_id"] == "run-9"


@pytest.mark.asyncio
async def testRefreshAllSkipsWhileThePreviousRunIsUnfinished():
    from app.services.refresh_service import RefreshAllService

    uow = FakeUow()
    task = SimpleNamespace(status="running", items_found=0, error_message=None, completed_at=None)
    uow.tasks.get_by_id = AsyncMock(return_value=task)
    queue = MagicMock()
    progress = MagicMock(
        refresh_progress=MagicMock(return_value=RefreshState(10, 4, True)),
        record_refresh_skip=MagicMock(return_value=1),
    )

    await RefreshAllService(
        queue, progress, uow_factory=uow.factory(), notify_admins=AsyncMock()
    ).run(task_id=5)

    progress.start.assert_not_called()
    queue.link.assert_not_called()
    assert task.status == "skipped" and task.completed_at is not None
    assert task.error_message == "Попереднє оновлення цін ще триває: 4 / 10"


@pytest.mark.asyncio
async def testRefreshAllChecksStableLinksLessOften(monkeypatch):
    from app.services.refresh_service import RefreshAllService

    monkeypatch.setattr(settings, "SCRAPE_STABLE_AFTER_DAYS", 7)
    monkeypatch.setattr(settings, "SCRAPE_STABLE_INTERVAL_HOURS", 3)
    uow = FakeUow()
    uow.links.due_ids_and_urls = AsyncMock(return_value=[(10, "https://shop.com/a")])
    progress = MagicMock(refresh_progress=MagicMock(return_value=RefreshState(0, 0, False)))
    now = datetime(2026, 12, 4, 12, tzinfo=UTC)

    await RefreshAllService(
        MagicMock(), progress, uow_factory=uow.factory(), clock=now.timestamp
    ).run()

    uow.links.due_ids_and_urls.assert_awaited_once_with(
        changed_since=now - timedelta(days=7), attempted_before=now - timedelta(hours=2)
    )
    progress.start.assert_called_once_with(1, scheduled_refresh=True)


@pytest.mark.parametrize(("hours", "valid"), [(0, True), (4, True), (5, False)])
def testStableIntervalMustLeaveRoomBeforeLinksLookStale(hours, valid):
    from pydantic import ValidationError

    from app.core.config import Settings

    def build():
        return Settings(SCRAPE_STABLE_INTERVAL_HOURS=hours, LINK_STALE_HOURS=6)

    if valid:
        build()
    else:
        with pytest.raises(ValidationError, match="LINK_STALE_HOURS"):
            build()


@pytest.mark.asyncio
async def testRefreshAllChecksEveryLinkWhenStableIntervalIsOff(monkeypatch):
    from app.services.refresh_service import RefreshAllService

    monkeypatch.setattr(settings, "SCRAPE_STABLE_INTERVAL_HOURS", 0)
    uow = FakeUow()
    uow.links.active_ids_and_urls = AsyncMock(return_value=[(10, "https://shop.com/a")])
    uow.links.due_ids_and_urls = AsyncMock()
    progress = MagicMock(refresh_progress=MagicMock(return_value=RefreshState(0, 0, False)))

    await RefreshAllService(MagicMock(), progress, uow_factory=uow.factory()).run()

    uow.links.due_ids_and_urls.assert_not_awaited()
    progress.start.assert_called_once_with(1, scheduled_refresh=True)


@pytest.mark.asyncio
async def testOverdueRefreshIsResetAndANewOneStarts(monkeypatch):
    from app.services.refresh_service import RefreshAllService

    monkeypatch.setattr(settings, "REFRESH_MAX_RUN_SECONDS", 5400)
    uow = FakeUow()
    uow.links.due_ids_and_urls = AsyncMock(return_value=[(10, "https://shop.com/a")])
    queue = MagicMock()
    progress = MagicMock(
        start=MagicMock(return_value="run-2"),
        refresh_progress=MagicMock(return_value=RefreshState(10, 4, False, started_at=1000.0)),
    )
    notify = AsyncMock()

    await RefreshAllService(
        queue,
        progress,
        uow_factory=uow.factory(),
        notify_admins=notify,
        clock=lambda: 1000.0 + 5460,
    ).run()

    progress.abandon_refresh.assert_called_once()
    progress.record_refresh_skip.assert_not_called()
    progress.start.assert_called_once_with(1, scheduled_refresh=True)
    message = notify.await_args.args[0]
    assert "скинуто автоматично" in message and "91 хв" in message and "4 / 10" in message
    record = uow.tasks.add.call_args.args[0]
    assert record.created_by_id is None and record.items_found == 4
    assert record.error_message == "Скинуто автоматично: тривав 91 хв, оброблено 4 / 10"
    assert record.created_at == datetime.fromtimestamp(1000.0 + 5460, UTC)


@pytest.mark.asyncio
async def testRefreshWithinTheTimeLimitIsNotReset(monkeypatch):
    from app.services.refresh_service import RefreshAllService

    monkeypatch.setattr(settings, "REFRESH_MAX_RUN_SECONDS", 5400)
    progress = MagicMock(
        refresh_progress=MagicMock(return_value=RefreshState(10, 4, False, started_at=1000.0)),
        record_refresh_skip=MagicMock(return_value=1),
    )

    await RefreshAllService(
        MagicMock(), progress, notify_admins=AsyncMock(), clock=lambda: 1000.0 + 3600
    ).run()

    progress.abandon_refresh.assert_not_called()
    progress.start.assert_not_called()
    progress.record_refresh_skip.assert_called_once()


@pytest.mark.asyncio
async def testAdminsAreAlertedOnceWhenRefreshesKeepBeingSkipped(monkeypatch):
    from app.services.refresh_service import RefreshAllService

    monkeypatch.setattr(settings, "REFRESH_SKIP_ALERT_AFTER", 3)
    progress = MagicMock(
        refresh_progress=MagicMock(return_value=RefreshState(10, 4, True)),
        record_refresh_skip=MagicMock(side_effect=[1, 2, 3, 4, 5]),
    )
    notify = AsyncMock()
    service = RefreshAllService(MagicMock(), progress, notify_admins=notify)

    for _ in range(5):
        await service.run()

    notify.assert_awaited_once()
    message = notify.await_args.args[0]
    assert "пропущено поспіль: 3" in message and "4 / 10" in message


def testRefreshWorkerMarksTaskWhenAnotherRunHoldsTheLock():
    from app.tasks import worker

    lock = MagicMock(acquire=MagicMock(return_value=False))
    redis = MagicMock(lock=MagicMock(return_value=lock))
    with (
        patch.object(worker, "get_redis", return_value=redis),
        patch.object(worker.RefreshAllService, "skip", new_callable=AsyncMock) as skip,
        patch.object(worker.RefreshAllService, "run", new_callable=AsyncMock) as run,
    ):
        worker.refresh_all_tracked_urls(task_id=8)

    skip.assert_awaited_once_with(8, "Попереднє оновлення цін ще ставиться в чергу")
    run.assert_not_called()
    lock.release.assert_not_called()


def testRefreshWorkerFailsTheTaskWhenQueueingCrashes():
    from app.tasks import worker

    lock = MagicMock(acquire=MagicMock(return_value=True))
    redis = MagicMock(lock=MagicMock(return_value=lock))
    with (
        patch.object(worker, "get_redis", return_value=redis),
        patch.object(worker.RefreshAllService, "run", side_effect=RuntimeError("redis down")),
        patch.object(worker.RefreshAllService, "fail", new_callable=AsyncMock) as fail,
    ):
        worker.refresh_all_tracked_urls(task_id=8)

    fail.assert_awaited_once_with(8, "Не вдалось поставити оновлення цін у чергу")
    lock.release.assert_called_once()


@pytest.mark.asyncio
async def testRefreshFailsTheTaskWhenLinksCannotBeLoaded():
    from app.services.refresh_service import RefreshAllService

    uow = FakeUow()
    uow.links.due_ids_and_urls = AsyncMock(side_effect=RuntimeError("db down"))
    task = SimpleNamespace(status="running", items_found=0, error_message=None, completed_at=None)
    uow.tasks.get_by_id = AsyncMock(return_value=task)
    progress = MagicMock(refresh_progress=MagicMock(return_value=RefreshState(0, 0, False)))
    notify = AsyncMock()

    await RefreshAllService(
        MagicMock(), progress, uow_factory=uow.factory(), notify_admins=notify
    ).run(task_id=5)

    progress.start.assert_not_called()
    assert task.status == "failed" and task.completed_at is not None
    assert task.error_message == "Не вдалось отримати посилання з бази даних"
    notify.assert_awaited_once()


@pytest.mark.asyncio
async def testShopHealthReportSilentWhenAllOk():
    from app.services.reports import ReportService

    uow = FakeUow()
    uow.links.active_with_partner_name = AsyncMock(return_value=[])
    send_admins = AsyncMock()

    await ReportService(send_admins=send_admins, uow_factory=uow.factory()).shop_health()

    send_admins.assert_not_awaited()


@pytest.mark.asyncio
async def testShopHealthReportIncludesFailedCanary():
    from app.core.config import settings
    from app.services.reports import ReportService

    uow = FakeUow()
    uow.links.active_with_partner_name = AsyncMock(return_value=[])
    scraper = FakeScraper(failure=FetchFailure(FailureKind.BLOCKED, "HTTP 403", 403))
    send_admins = AsyncMock()

    with patch.object(settings, "SCRAPE_CANARY_URLS", "https://rozetka.com.ua/ua/p1/"):
        await ReportService(
            send_admins=send_admins, scraper_factory=lambda: scraper, uow_factory=uow.factory()
        ).shop_health()

    text = send_admins.await_args.args[0]
    assert "rozetka.com.ua/ua/p1" in text and "HTTP 403" in text


@pytest.mark.asyncio
async def testDumpingReportEscapesAndSplitsLongMessages():
    from app.services.reports import ReportService

    rows = [
        SimpleNamespace(
            article=f"A<{i}>",
            rrp_price=100,
            wholesale_price=None,
            price=90,
            partner_name="Shop & Co",
        )
        for i in range(200)
    ]
    uow = FakeUow()
    uow.prices.dumping = AsyncMock(return_value=rows)
    uow.prices.availability_mismatches = AsyncMock(
        return_value=[SimpleNamespace(article="B1", partner_name="Shop")]
    )
    send_channel = AsyncMock()

    await ReportService(send_channel=send_channel, uow_factory=uow.factory()).dumping()

    uow.prices.dumping.assert_awaited_once_with(by_article=True)
    messages = [c.args[0] for c in send_channel.await_args_list]
    assert len(messages) > 1 and all(len(m) <= 4000 for m in messages)
    joined = "\n".join(messages)
    assert "A&lt;0&gt;" in joined and "Shop &amp; Co" in joined and "Некоректна наявність" in joined


@pytest.mark.asyncio
async def testDumpingReportSilentWithoutRows():
    from app.services.reports import ReportService

    uow = FakeUow()
    uow.prices.dumping = AsyncMock(return_value=[])
    uow.prices.availability_mismatches = AsyncMock(return_value=[])
    send_channel = AsyncMock()

    await ReportService(send_channel=send_channel, uow_factory=uow.factory()).dumping()

    send_channel.assert_not_awaited()


def testCeleryQueueSendsTasksByName():
    from app.tasks.celery_app import celery_app
    from app.tasks.queue import CeleryScrapeQueue

    with patch.object(celery_app, "send_task") as send:
        CeleryScrapeQueue().link(7, run_id="r", countdown=30)

    send.assert_called_once_with(
        "app.tasks.worker.scrape_item_link", args=[7], kwargs={"run_id": "r"}, countdown=30
    )


@pytest.mark.asyncio
async def testScrapeBelowRrpKeepsThePageAsEvidence():
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)
    uow = _uowWith(_makeLink(), existing, rrp=Decimal("1000"))
    scraper = FakeScraper(_scraped(800.0))
    scraper.last_page = "<html>800 ₴</html>"

    await _run(uow, scraper)

    evidence = uow.evidence.add.call_args.args[0]
    assert (evidence.price, evidence.rrp_price, evidence.link_id) == (
        Decimal("800"),
        Decimal("1000"),
        1,
    )
