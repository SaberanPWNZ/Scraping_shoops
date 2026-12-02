import logging

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.scrubber import DEFAULT_DENYLIST, EventScrubber

from app.core.config import settings

logger = logging.getLogger(__name__)

_DENYLIST = [*DEFAULT_DENYLIST, "telegram_id", "phone", "email", "hashed_password"]
_HEADERS_KEPT = {"user-agent", "content-type", "accept", "referer"}


def _scrub(event, _hint):
    request = event.get("request")
    if request:
        headers = request.get("headers") or {}
        request["headers"] = {k: v for k, v in headers.items() if k.lower() in _HEADERS_KEPT}
        request.pop("cookies", None)
        request.pop("data", None)
    event.pop("user", None)
    return event


def init_monitoring(component: str) -> bool:
    if not settings.SENTRY_DSN:
        return False
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.SENTRY_ENVIRONMENT,
        release=settings.SENTRY_RELEASE or None,
        traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
        send_default_pii=False,
        max_request_body_size="never",
        include_local_variables=False,
        event_scrubber=EventScrubber(denylist=_DENYLIST, recursive=True),
        before_send=_scrub,
        integrations=[LoggingIntegration(level=logging.INFO, event_level=logging.ERROR)],
    )
    sentry_sdk.set_tag("component", component)
    logger.info("Sentry error reporting enabled for %s", component)
    return True
