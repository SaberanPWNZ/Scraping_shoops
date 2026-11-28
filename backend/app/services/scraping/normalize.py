import re

_AVAILABILITY = {
    "instock": "in_stock",
    "in_stock": "in_stock",
    "limitedavailability": "in_stock",
    "onlineonly": "in_stock",
    "instoreonly": "in_stock",
    "outofstock": "out_of_stock",
    "out_of_stock": "out_of_stock",
    "soldout": "out_of_stock",
    "discontinued": "out_of_stock",
    "preorder": "preorder",
    "backorder": "preorder",
    "presale": "preorder",
}

_PRICE_TOKEN_RE = re.compile(r"\d[\d\s  .,]*")


def normalize_availability(value: str) -> str:
    low = value.lower().strip().rstrip("/")
    return _AVAILABILITY.get(low.split("/")[-1], _AVAILABILITY.get(low, "unknown"))


def clean_price(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = _PRICE_TOKEN_RE.search(str(value))
    if not match:
        return None
    try:
        cleaned = re.sub(r"[^\d,.]", "", match.group()).replace(",", ".").strip(".")
        parts = cleaned.split(".")
        if len(parts) > 2:
            cleaned = "".join(parts[:-1]) + "." + parts[-1]
        return float(cleaned) if cleaned else None
    except (ValueError, TypeError):
        return None
