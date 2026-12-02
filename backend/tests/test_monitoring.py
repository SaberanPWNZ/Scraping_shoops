import logging
from unittest.mock import patch
from uuid import uuid4

import pytest
import sentry_sdk
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sentry_sdk.transport import Transport

from app.core import monitoring


class RecordingTransport(Transport):
    def __init__(self, options=None):
        super().__init__(options)
        self.events = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.type == "event":
                self.events.append(item.payload.json)


@pytest.fixture
def sentry():
    transport = RecordingTransport()
    real_init = sentry_sdk.init

    def init_with_transport(**options):
        return real_init(**options, transport=transport)

    with (
        patch.object(monitoring.settings, "SENTRY_DSN", "https://key@sentry.example/1"),
        patch.object(monitoring.sentry_sdk, "init", init_with_transport),
    ):
        assert monitoring.init_monitoring("api") is True
    yield transport
    sentry_sdk.get_client().close()
    real_init()


def testMonitoringIsOffWithoutDsn():
    with (
        patch.object(monitoring.settings, "SENTRY_DSN", ""),
        patch.object(monitoring.sentry_sdk, "init") as init,
    ):
        assert monitoring.init_monitoring("api") is False
    init.assert_not_called()


def testApiErrorIsReportedWithoutSecretsOrPersonalData(sentry):
    # Random values: Sentry also sends source lines around the failing frame.
    token, session, password, email = (uuid4().hex for _ in range(4))
    app = FastAPI()

    @app.post("/boom")
    async def boom(body: dict):
        user_email = body["email"]  # noqa: F841
        raise RuntimeError("boom")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.post(
        "/boom",
        json={"password": password, "email": email},
        headers={"Authorization": f"Bearer {token}", "Cookie": f"session={session}"},
    )
    sentry_sdk.flush()

    assert response.status_code == 500
    [event] = sentry.events
    assert event["exception"]["values"][-1]["value"] == "boom"
    assert event["tags"]["component"] == "api"
    dumped = str(event)
    for secret in (token, session, password, email):
        assert secret not in dumped
    assert "user" not in event


def testErrorLogsBecomeEventsButWarningsDoNot(sentry):
    log = logging.getLogger("app.tasks.worker")
    log.warning("retrying")
    log.error("exhausted retries for id=%s", 7)
    sentry_sdk.flush()

    assert [e["logentry"]["message"] for e in sentry.events] == ["exhausted retries for id=%s"]
