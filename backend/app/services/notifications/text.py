import re
from decimal import Decimal
from html import escape, unescape
from urllib.parse import urlsplit

TELEGRAM_MAX_LEN = 4000


def money(value: Decimal) -> str:
    return f"{value:.2f}".removesuffix(".00")


def price_arrow(old: Decimal, new: Decimal) -> str:
    return "📈" if new > old else "📉"


def rrp_status(price: Decimal, rrp: Decimal | None) -> tuple[str, str] | None:
    if not rrp:
        return None
    if price == rrp:
        return "🟢", "=РРЦ"
    percent = abs(round((price - rrp) / rrp * 100))
    delta = f"{percent}%" if percent else "&lt;1%"
    return ("🔴", f"−{delta}") if price < rrp else ("🟡", f"+{delta}")


def availability_text(available: bool) -> str:
    return "🟢 є" if available else "🔴 немає"


def rrp_tail(price: Decimal, rrp: Decimal | None) -> str:
    status = rrp_status(price, rrp)
    return f" {status[0]}{status[1]}" if status else ""


def subject(title: str, url: str) -> str:
    return escape(title or urlsplit(url).netloc.removeprefix("www.") or url)


def plain_text(html: str) -> str:
    return unescape(re.sub(r"</?[a-zA-Z][^<>]*>", "", html))


def chunk_lines(lines: list[str], max_len: int = TELEGRAM_MAX_LEN) -> list[str]:
    chunks = []
    current = ""
    for line in lines:
        line = line[:max_len]
        if current and len(current) + len(line) + 1 > max_len:
            chunks.append(current.strip("\n"))
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current.strip("\n"):
        chunks.append(current.strip("\n"))
    return chunks


def plural_uk(count: int, forms: tuple[str, str, str]) -> str:
    if count % 10 == 1 and count % 100 != 11:
        return forms[0]
    if 2 <= count % 10 <= 4 and not 12 <= count % 100 <= 14:
        return forms[1]
    return forms[2]
