import logging
import random
import time
from urllib.parse import urlparse

from app.core.config import settings

logger = logging.getLogger(__name__)

# Reserves the next free slot for a domain atomically across all workers.
# Returns the slot start in ms, or -1 when the queue is longer than max_wait.
_RESERVE_SLOT_LUA = """
local now = tonumber(ARGV[1])
local interval = tonumber(ARGV[2])
local max_wait = tonumber(ARGV[3])
local next_free = tonumber(redis.call('GET', KEYS[1]) or '0')
local slot = math.max(now, next_free)
if slot - now > max_wait then
    return -1
end
redis.call('SET', KEYS[1], slot + interval, 'PX', interval + max_wait)
return slot
"""


class DomainRateLimitedError(Exception):
    pass


def domain_of(url: str) -> str:
    netloc = urlparse(url).netloc.lower()
    return netloc[4:] if netloc.startswith("www.") else netloc


def domain_interval(domain: str) -> float:
    overrides = settings.scrape_domain_intervals
    for key, interval in overrides.items():
        if domain == key or domain.endswith("." + key):
            return interval
    return settings.SCRAPE_DOMAIN_MIN_INTERVAL


def reserve_slot(url: str) -> float:
    """Seconds to wait before requesting url. Raises DomainRateLimitedError if the queue is full."""
    from app.core.redis import get_redis

    domain = domain_of(url)
    interval = domain_interval(domain) + random.uniform(0, settings.SCRAPE_DOMAIN_JITTER)
    now_ms = int(time.time() * 1000)
    max_wait_ms = settings.SCRAPE_DOMAIN_MAX_WAIT * 1000

    r = get_redis()
    try:
        slot = int(
            r.eval(
                _RESERVE_SLOT_LUA,
                1,
                f"domain_rl:{domain}",
                now_ms,
                int(interval * 1000),
                max_wait_ms,
            )
        )
    finally:
        r.close()

    if slot < 0:
        raise DomainRateLimitedError(
            f"{domain}: queue longer than {settings.SCRAPE_DOMAIN_MAX_WAIT}s"
        )
    return max(0.0, (slot - now_ms) / 1000)
