import csv
import io
from collections.abc import Iterable

_BOM = "\ufeff"

_DUMPING_HEADER = [
    "Партнер",
    "Артикул",
    "Назва",
    "Бренд",
    "Ціна партнера",
    "РРЦ",
    "Різниця",
    "Оптова ціна",
    "Нижче опту",
    "Наявність",
]
_PARTNER_LINKS_HEADER = [
    "Артикул",
    "Назва товару",
    "Бренд",
    "EAN",
    "РРЦ",
    "Ціна партнера",
    "Різниця",
    "Наявність",
    "URL",
]


def _yes_no(value: bool) -> str:
    return "Так" if value else "Ні"


def _csv(header: list[str], rows: Iterable[list]) -> str:
    buf = io.StringIO()
    buf.write(_BOM)
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue()


def dumping_csv(rows) -> str:
    def line(row) -> list:
        rrp, price = float(row.rrp_price), float(row.price)
        return [
            row.partner_name,
            row.article or "",
            row.name,
            row.brand or "",
            price,
            rrp,
            round(price - rrp, 2),
            float(row.wholesale_price) if row.wholesale_price else "",
            _yes_no(bool(row.wholesale_price) and price < float(row.wholesale_price)),
            _yes_no(row.is_available),
        ]

    return _csv(_DUMPING_HEADER, (line(row) for row in rows))


def partner_links_csv(rows) -> str:
    def line(row) -> list:
        link, item, item_price = row
        price = float(item_price.price) if item_price and item_price.price else None
        rrp = float(item.rrp_price) if item.rrp_price else None
        diff = round(price - rrp, 2) if price is not None and rrp is not None else None
        return [
            item.article or "",
            item.name,
            item.brand or "",
            item.ean or "",
            rrp or "",
            price or "",
            diff if diff is not None else "",
            _yes_no(item_price and item_price.is_available),
            link.partner_url,
        ]

    return _csv(_PARTNER_LINKS_HEADER, (line(row) for row in rows))
