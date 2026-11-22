from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services.link_health import link_health

NOW = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)


def _link(attempt_h=None, success_h=None, failures=0):
    return SimpleNamespace(
        last_attempt_at=NOW - timedelta(hours=attempt_h) if attempt_h is not None else None,
        last_success_at=NOW - timedelta(hours=success_h) if success_h is not None else None,
        consecutive_failures=failures,
    )


@pytest.mark.parametrize(
    "link,expected",
    [
        (_link(), "pending"),
        (_link(attempt_h=0, success_h=0), "ok"),
        (_link(attempt_h=0, success_h=1, failures=1), "warning"),
        (_link(attempt_h=0, success_h=1, failures=3), "failing"),
        (_link(attempt_h=0, success_h=7), "stale"),
        (_link(attempt_h=0, success_h=None, failures=1), "stale"),
    ],
)
def testLinkHealth(link, expected):
    assert link_health(link, now=NOW) == expected
