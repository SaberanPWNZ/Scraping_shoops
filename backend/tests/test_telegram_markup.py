import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.notifications import telegram
from app.services.notifications.digest import render_digest, to_entry
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    LinkDisabled,
    LinkFailing,
    LinkRecovered,
    PriceChanged,
    PriceRejected,
    RrpCrossed,
    ShopParserBroken,
    ShopParserRecovered,
    UserRegistered,
)
from app.services.notifications.text import plain_text

ALLOWED_TAGS = {"b", "i", "u", "s", "a", "code", "pre", "blockquote"}
TAG = re.compile(r"</?([a-z]+)(\s[^<>]*)?>")
ENTITY = re.compile(r"&(lt|gt|amp|quot|#\d+|#x[0-9a-fA-F]+);")

ITEM = 'Wacom <Intuos> & "Pro"'
SHOP = "Shop & Co <b>"
TITLE = f"{SHOP} · {ITEM}"


def markup_errors(text: str) -> list[str]:
    errors, stack, i = [], [], 0
    if len(text) > 4096:
        errors.append(f"length {len(text)}")
    while i < len(text):
        if text[i] == "<":
            tag = TAG.match(text, i)
            if not tag or tag.group(1) not in ALLOWED_TAGS:
                errors.append(f"bare '<' at {i}: {text[max(0, i - 10) : i + 10]!r}")
                i += 1
                continue
            if tag.group(0).startswith("</"):
                if not stack or stack.pop() != tag.group(1):
                    errors.append(f"unbalanced {tag.group(0)}")
            else:
                stack.append(tag.group(1))
            i = tag.end()
            continue
        if text[i] == "&" and not ENTITY.match(text, i):
            errors.append(f"bare '&' at {i}")
        if text[i] == ">":
            errors.append(f"bare '>' at {i}")
        i += 1
    return errors + ([f"unclosed {stack}"] if stack else [])


def _link(item_id=1, rrp="3000"):
    return LinkContext(item_id, ITEM, 2, SHOP, "<i>A</i>", 'https://s.ua/?a=1&b="x"', Decimal(rrp))


def _messages():
    link = _link()
    yield from (
        telegram.format_price_changed(PriceChanged(link, Decimal(old), Decimal(new)))
        for old, new in (("3200", "2700"), ("2990", "2999"), ("3000", "3001"), ("2900", "3000"))
    )
    yield from (
        telegram.format_rrp_crossed(RrpCrossed(link, Decimal(p), Decimal(p) < 3000))
        for p in ("2999", "3000", "3500")
    )
    yield telegram.format_availability_changed(AvailabilityChanged(link, True, False))
    for title in (TITLE, ""):
        yield telegram.format_price_rejected(
            PriceRejected("https://s.ua/<x>", None, 0, True, title)
        )
        yield telegram.format_price_rejected(
            PriceRejected("u", Decimal("3000"), Decimal("30"), False, title)
        )
        yield telegram.format_link_failing(LinkFailing("u", "Помилка: <html> & 'x'", 3, title))
        yield telegram.format_link_recovered(LinkRecovered("u", 3, title))
        yield telegram.format_link_disabled(LinkDisabled("u", " (<404>)", title))
    yield telegram.format_shop_parser_broken(ShopParserBroken(SHOP, "s", 7, 10, "u", "<r>", b"x"))
    yield telegram.format_shop_parser_recovered(ShopParserRecovered(SHOP))
    yield telegram.format_user_registered(UserRegistered("<x>@b.ua & co", "Ім'я <b>", "<1>"))

    now = datetime.now(UTC)
    entries = []
    for i in range(120):
        link = _link(item_id=i)
        entries.append(to_entry(PriceChanged(link, Decimal("3000"), Decimal(2990 + i % 20)), now))
        entries.append(to_entry(AvailabilityChanged(link, True, i % 2 == 0), now))
        entries.append(to_entry(RrpCrossed(_link(1000 + i), Decimal("2999"), True), now))
    yield from render_digest(entries, now + timedelta(minutes=1))


@pytest.mark.parametrize("text", list(_messages()))
def testEveryMessageIsValidTelegramHtml(text):
    assert markup_errors(text) == []


def testPlainTextDropsTagsAndUnescapes():
    assert plain_text("<b>Shop &amp; Co &lt;b&gt;</b> · −&lt;1%") == "Shop & Co <b> · −<1%"


def _response(status, text=""):
    response = MagicMock(status_code=status, text=text)
    response.raise_for_status = MagicMock(
        side_effect=None if status < 400 else RuntimeError(str(status))
    )
    return response


async def _send(*responses):
    client = MagicMock()
    client.post = AsyncMock(side_effect=list(responses))
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    with (
        patch.object(telegram.settings, "TELEGRAM_BOT_TOKEN", "t"),
        patch.object(telegram.httpx, "AsyncClient", return_value=client),
    ):
        ok = await telegram.send_to_chat("1", "<b>A &amp; B</b> <broken")
    return ok, [call.kwargs["json"] for call in client.post.await_args_list]


async def testRejectedMarkupIsResentAsPlainText():
    ok, payloads = await _send(
        _response(400, '{"description":"Bad Request: can\'t parse entities"}'), _response(200)
    )
    assert ok is True
    assert payloads[1]["text"] == "A & B <broken" and "parse_mode" not in payloads[1]


async def testOtherFailuresAreNotRetried():
    ok, payloads = await _send(_response(403, "Forbidden: bot was blocked"))
    assert ok is False and len(payloads) == 1
