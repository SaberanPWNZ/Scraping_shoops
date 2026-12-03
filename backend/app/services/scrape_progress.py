import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import NamedTuple

from app.core import redis as redis_client

logger = logging.getLogger(__name__)

CURRENT_RUN_KEY = "scrape_progress:current"
REFRESH_RUN_KEY = "scrape_progress:refresh"
REFRESH_STARTED_KEY = "scrape_progress:refresh_started"
REFRESH_SKIPS_KEY = "scrape_progress:refresh_skips"
REFRESH_SKIPS_TTL_SECONDS = 24 * 3600
RUN_ID_PATTERN = r"^[0-9a-f]{32}$"
TTL_SECONDS = 7200
REFRESH_LOCK_KEY = "refresh_all_lock"


def _total_key(run_id: str) -> str:
    return f"scrape_progress:{run_id}:total"


def _done_key(run_id: str) -> str:
    return f"scrape_progress:{run_id}:done"


def _abandoned_key(run_id: str) -> str:
    return f"scrape_progress:{run_id}:abandoned"


def _decode(value):
    return value.decode() if isinstance(value, bytes) else value


class RefreshState(NamedTuple):
    total: int
    done: int
    queueing: bool
    started_at: float = 0.0

    @property
    def unfinished(self) -> bool:
        return self.total > self.done

    @property
    def active(self) -> bool:
        return self.queueing or self.unfinished

    def started(self) -> datetime | None:
        return datetime.fromtimestamp(self.started_at, UTC) if self.started_at else None

    def overdue(self, now: float, max_seconds: float) -> bool:
        return self.unfinished and self.started_at > 0 and now - self.started_at >= max_seconds

    def describe(self) -> str:
        return f"Попереднє оновлення цін ще триває: {self.done} / {self.total}"


class ScrapeProgress:
    """Counters of a bulk scrape run; only tasks queued with that run's id count towards it."""

    def __init__(
        self, redis_factory: Callable | None = None, clock: Callable[[], float] = time.time
    ):
        self._redis_factory = redis_factory
        self._clock = clock

    def _redis(self):
        return (self._redis_factory or redis_client.get_redis)()

    def start(self, total: int, *, scheduled_refresh: bool = False) -> str:
        run_id = uuid.uuid4().hex
        r = self._redis()
        try:
            pipe = r.pipeline()
            pipe.set(_total_key(run_id), total, ex=TTL_SECONDS)
            pipe.set(_done_key(run_id), 0, ex=TTL_SECONDS)
            pipe.set(CURRENT_RUN_KEY, run_id, ex=TTL_SECONDS)
            if scheduled_refresh:
                pipe.set(REFRESH_RUN_KEY, run_id, ex=TTL_SECONDS)
                pipe.set(REFRESH_STARTED_KEY, self._clock(), ex=TTL_SECONDS)
                pipe.delete(REFRESH_SKIPS_KEY)
            pipe.execute()
        finally:
            r.close()
        return run_id

    def increment(self, run_id: str | None) -> None:
        if not run_id:
            return
        try:
            r = self._redis()
            try:
                pipe = r.pipeline()
                pipe.incr(_done_key(run_id))
                pipe.expire(_done_key(run_id), TTL_SECONDS)
                pipe.execute()
            finally:
                r.close()
        except Exception as exc:
            logger.debug("scrape progress increment failed: %s", exc)

    def read(self, run_id: str | None = None) -> tuple[int, int]:
        try:
            r = self._redis()
            try:
                run_id = _decode(run_id or r.get(CURRENT_RUN_KEY))
                if not run_id:
                    return 0, 0
                total, done = r.mget(_total_key(run_id), _done_key(run_id))
                return int(total or 0), int(done or 0)
            finally:
                r.close()
        except Exception as exc:
            logger.debug("scrape progress read failed: %s", exc)
            return 0, 0

    def refresh_progress(self) -> RefreshState:
        try:
            r = self._redis()
            try:
                run_id, started_at = r.mget(REFRESH_RUN_KEY, REFRESH_STARTED_KEY)
                queueing = r.exists(REFRESH_LOCK_KEY) == 1
            finally:
                r.close()
        except Exception as exc:
            logger.debug("refresh progress read failed: %s", exc)
            return RefreshState(0, 0, False)
        run_id = _decode(run_id)
        total, done = self.read(run_id) if run_id else (0, 0)
        return RefreshState(total, done, queueing, float(started_at or 0))

    def record_refresh_skip(self) -> int:
        try:
            r = self._redis()
            try:
                skips = int(r.incr(REFRESH_SKIPS_KEY))
                r.expire(REFRESH_SKIPS_KEY, REFRESH_SKIPS_TTL_SECONDS)
                return skips
            finally:
                r.close()
        except Exception as exc:
            logger.debug("refresh skip count failed: %s", exc)
            return 0

    def abandon_refresh(self) -> None:
        r = self._redis()
        try:
            run_id = _decode(r.get(REFRESH_RUN_KEY))
            pipe = r.pipeline()
            if run_id:
                pipe.set(_abandoned_key(run_id), 1, ex=TTL_SECONDS)
            pipe.delete(REFRESH_RUN_KEY, REFRESH_STARTED_KEY, REFRESH_SKIPS_KEY)
            pipe.execute()
        finally:
            r.close()

    def is_abandoned(self, run_id: str | None) -> bool:
        if not run_id:
            return False
        try:
            r = self._redis()
            try:
                return r.exists(_abandoned_key(run_id)) == 1
            finally:
                r.close()
        except Exception as exc:
            logger.debug("abandoned run check failed: %s", exc)
            return False

    def refresh_skips(self) -> int:
        try:
            r = self._redis()
            try:
                return int(r.get(REFRESH_SKIPS_KEY) or 0)
            finally:
                r.close()
        except Exception as exc:
            logger.debug("refresh skip read failed: %s", exc)
            return 0


@dataclass(frozen=True)
class StreamLimits:
    poll_seconds: float
    keepalive_seconds: float
    idle_seconds: float
    stall_seconds: float


async def progress_events(
    read: Callable[[], Awaitable[tuple[int, int]]],
    limits: StreamLimits,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> AsyncIterator[str]:
    last_state: tuple[int, int] | None = None
    changed_at = sent_at = clock()
    while True:
        total, done = await read()
        now = clock()
        if (total, done) != last_state:
            last_state, changed_at, sent_at = (total, done), now, now
            yield f"data: {json.dumps({'total': total, 'done': done})}\n\n"
            if total > 0 and done >= total:
                return
        elif now - changed_at >= (limits.stall_seconds if total else limits.idle_seconds):
            return
        elif now - sent_at >= limits.keepalive_seconds:
            sent_at = now
            yield ": keepalive\n\n"
        await sleep(limits.poll_seconds)
