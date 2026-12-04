import csv
import io
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Font

_BOM = "\ufeff"

_DUMPING_HEADER = [
    "Партнер",
    "Артикул",
    "Назва",
    "Бренд",
    "Ціна партнера",
    "РРЦ",
    "Різниця",
    "Партнерська ціна",
    "Нижче партнерської",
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


_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe_text(value):
    # Spreadsheet apps run cells starting with these characters as formulas.
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def _csv(header: list[str], rows: Iterable[list]) -> str:
    buf = io.StringIO()
    buf.write(_BOM)
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows([safe_text(v) for v in row] for row in rows)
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


def _number(value):
    return float(value) if isinstance(value, Decimal) else value


def _sheet(wb: Workbook, title: str, header: list[str], rows: Iterable[list], widths: list[int]):
    ws = wb.create_sheet(title)
    ws.append(header)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append([_number(v) for v in row])
        for cell in ws[ws.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    for column, width in zip("ABCDEFGHIJ", widths, strict=False):
        ws.column_dimensions[column].width = width
    ws.freeze_panes = "A2"
    return ws


def _utc(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M")


def _days(start: datetime, end: datetime) -> float:
    return round((end - start).total_seconds() / 86400, 1)


def partner_report_xlsx(report) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    pct = f"{report.avg_deviation_pct}%" if report.avg_deviation_pct is not None else "—"
    _sheet(
        wb,
        "Зведення",
        ["Показник", "Значення"],
        [
            ["Партнер", report.name],
            ["Сформовано", report.generated_at.strftime("%Y-%m-%d %H:%M UTC")],
            ["Активних прив'язок", report.links],
            ["В наявності", report.in_stock],
            ["Немає в наявності", report.out_of_stock],
            ["Без ціни", report.no_price],
            ["З РРЦ", report.with_rrp],
            ["Нижче РРЦ", report.below_rrp],
            ["Рівно РРЦ", report.at_rrp],
            ["Вище РРЦ", report.above_rrp],
            ["Нижче партнерської ціни", report.below_wholesale],
            ["Середнє відхилення від РРЦ", pct],
            ["Прив'язок, що не оновлюються", report.failing_links],
        ],
        [32, 28],
    )
    _sheet(
        wb,
        "Нижче РРЦ",
        [
            "Артикул",
            "Назва",
            "Ціна",
            "РРЦ",
            "Відхилення, %",
            "Партнерська ціна",
            "Нижче партнерської",
            "URL",
        ],
        (
            [
                d.article or "",
                d.name,
                d.price,
                d.rrp,
                d.deviation_pct,
                d.wholesale if d.wholesale is not None else "",
                _yes_no(d.below_wholesale),
                d.url,
            ]
            for d in report.dumping
        ),
        [16, 48, 12, 12, 14, 12, 12, 60],
    )
    _sheet(
        wb,
        "Динаміка",
        ["Тиждень з", "Товарів в наявності", "З них нижче РРЦ"],
        ([w.week_start.isoformat(), w.observed, w.below_rrp] for w in report.weeks),
        [14, 22, 18],
    )
    _sheet(
        wb,
        "Історія порушень",
        [
            "Артикул",
            "Назва",
            "РРЦ",
            "Мінімальна ціна",
            "Відхилення, %",
            "Початок",
            "Кінець",
            "Тривалість, дн",
        ],
        (
            [
                v.article or "",
                v.name,
                v.rrp,
                v.min_price,
                v.max_deviation_pct,
                _utc(v.started_at),
                _utc(v.ended_at) if v.ended_at else "триває",
                _days(v.started_at, v.ended_at or report.generated_at),
            ]
            for v in report.violations
        ),
        [16, 48, 12, 14, 14, 18, 18, 14],
    )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
