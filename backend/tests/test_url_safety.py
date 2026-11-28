from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.core.url_safety import (
    UnsafeRequestError,
    UnsafeURLError,
    safe_async_client,
    validate_public_url,
    validate_url_syntax,
)


@pytest.mark.parametrize(
    "url",
    [
        "http://redis:6379/",
        "http://db:5432",
        "http://localhost:8000/api",
        "http://127.0.0.1/",
        "http://10.0.0.5/admin",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "https://user:pass@shop.com/p",
        "ftp://shop.com/file",
        "file:///etc/passwd",
        "not a url",
    ],
)
def testValidateUrlSyntaxRejectsInternalTargets(url):
    with pytest.raises(UnsafeURLError):
        validate_url_syntax(url)


def testValidateUrlSyntaxAcceptsShopUrl():
    url = "https://rozetka.com.ua/ua/wacom-ctl-4100k-s/p599607184/"
    assert validate_url_syntax(f"  {url} ") == url


def testValidatePublicUrlRejectsHostResolvingToPrivateIp():
    with (
        patch("app.core.url_safety._resolve", return_value=["172.18.0.3"]),
        pytest.raises(UnsafeURLError),
    ):
        validate_public_url("https://evil.example.com/")


def testValidatePublicUrlRejectsIfAnyAddressIsPrivate():
    with (
        patch("app.core.url_safety._resolve", return_value=["93.184.216.34", "10.0.0.1"]),
        pytest.raises(UnsafeURLError),
    ):
        validate_public_url("https://mixed.example.com/")


async def testSafeClientBlocksRedirectToInternalHost():
    def handler(request):
        if request.url.host == "shop.example.com":
            return httpx.Response(302, headers={"Location": "http://internal.example.com/"})
        return httpx.Response(200, text="secret")

    def resolve(host, port):
        return ["10.0.0.7"] if host == "internal.example.com" else ["93.184.216.34"]

    async def run():
        async with safe_async_client(
            transport=httpx.MockTransport(handler), follow_redirects=True
        ) as client:
            await client.get("https://shop.example.com/p/1")

    with (
        patch("app.core.url_safety._resolve", side_effect=resolve),
        pytest.raises(UnsafeRequestError),
    ):
        await run()


async def testScrapeRefusesUnsafeUrlWithoutFetching():
    from app.services.scraping.models import FailureKind
    from app.services.scraping.scraper import ProductScraper

    scraper = ProductScraper()
    with (
        patch("app.core.url_safety._resolve", return_value=["127.0.0.1"]),
        patch.object(ProductScraper, "_scrape") as mock_scrape,
    ):
        assert await scraper.scrape("https://sneaky.example.com/") is None
    mock_scrape.assert_not_called()
    assert scraper.last_failure.kind == FailureKind.UNSAFE


@pytest.mark.parametrize(
    "factory",
    [
        lambda: __import__("app.api.v1.partners", fromlist=["x"]).LinkCreate(
            item_id=1, partner_url="http://redis:6379"
        ),
        lambda: __import__("app.api.v1.webhooks", fromlist=["x"]).WebhookCreate(
            url="http://169.254.169.254/"
        ),
        lambda: __import__("app.api.v1.tracking", fromlist=["x"]).AddURLIn(url="http://db:5432"),
    ],
    ids=["link", "webhook", "tracked-url"],
)
def testApiSchemasRejectInternalUrls(factory):
    with pytest.raises(ValidationError):
        factory()


@pytest.mark.parametrize(
    "is_staff,is_superuser,allowed",
    [(False, False, False), (True, False, True), (False, True, True)],
)
async def testStaffDependency(is_staff, is_superuser, allowed):
    from app.core.dependencies import get_current_staff_user

    user = SimpleNamespace(is_staff=is_staff, is_superuser=is_superuser)
    if allowed:
        assert await get_current_staff_user(current_user=user) is user
    else:
        with pytest.raises(HTTPException) as exc:
            await get_current_staff_user(current_user=user)
        assert exc.value.status_code == 403
