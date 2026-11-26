import logging
import uuid
from typing import Callable, Optional, Tuple

from app.core import redis as redis_client

logger = logging.getLogger(__name__)

CURRENT_RUN_KEY = "scrape_progress:current"
TTL_SECONDS = 7200
REFRESH_LOCK_KEY = "refresh_all_lock"


def _total_key(run_id: str) -> str:
    return f"scrape_progress:{run_id}:total"


def _done_key(run_id: str) -> str:
    return f"scrape_progress:{run_id}:done"


class ScrapeProgress:
    """Counters of a bulk scrape run; only tasks queued with that run's id count towards it."""

    def __init__(self, redis_factory: Optional[Callable] = None):
        self._redis_factory = redis_factory

    def _redis(self):
        return (self._redis_factory or redis_client.get_redis)()

    def start(self, total: int) -> str:
        run_id = uuid.uuid4().hex
        r = self._redis()
        try:
            pipe = r.pipeline()
            pipe.set(_total_key(run_id), total, ex=TTL_SECONDS)
            pipe.set(_done_key(run_id), 0, ex=TTL_SECONDS)
            pipe.set(CURRENT_RUN_KEY, run_id, ex=TTL_SECONDS)
            pipe.execute()
        finally:
            r.close()
        return run_id

    def increment(self, run_id: Optional[str]) -> None:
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

    def read(self) -> Tuple[int, int]:
        try:
            r = self._redis()
            try:
                run_id = r.get(CURRENT_RUN_KEY)
                if not run_id:
                    return 0, 0
                if isinstance(run_id, bytes):
                    run_id = run_id.decode()
                total, done = r.mget(_total_key(run_id), _done_key(run_id))
                return int(total or 0), int(done or 0)
            finally:
                r.close()
        except Exception as exc:
            logger.debug("scrape progress read failed: %s", exc)
            return 0, 0

    def refresh_running(self) -> Optional[bool]:
        """Whether a scheduled refresh holds its lock; None when Redis is unavailable."""
        try:
            r = self._redis()
            try:
                return r.exists(REFRESH_LOCK_KEY) == 1
            finally:
                r.close()
        except Exception as exc:
            logger.debug("refresh lock check failed: %s", exc)
            return None
