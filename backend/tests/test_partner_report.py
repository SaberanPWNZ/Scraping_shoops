import io
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

from openpyxl import load_workbook

from app.api.responses import content_disposition
from app.services import exports
from app.services.partner_report import PartnerReport, fill_weeks, summarize, week_start
from app.services.rrp_violations import RrpViolation


def _row(item_id, price=None, available=True, rrp="100", wholesale=None, failures=0, name=None):
    link = SimpleNamespace(consecutive_failures=failures, partner_url=f"https://s.ua/{item_id}")
    item = SimpleNamespace(
        id=item_id,
        article=f"A{item_id}",
        name=name or f"Item {item_id}",
        rrp_price=Decimal(rrp) if rrp else None,
        wholesale_price=Decimal(wholesale) if wholesale else None,
    )
    item_price = (
        SimpleNamespace(price=Decimal(price), is_available=available) if price is not None else None
    )
    return link, item, item_price


def _report(rows):
    report = PartnerReport(1, "Rozetka", "rozetka", datetime(2026, 12, 2, tzinfo=UTC))
    return summarize(report, rows, failure_threshold=3)


def testSummaryCountsStockAndRrpPositions():
    report = _report(
        [
            _row(1, "90", wholesale="95"),
            _row(2, "80", failures=3),
            _row(3, "100"),
            _row(4, "120"),
            _row(5, "50", available=False),
            _row(6),
            _row(7, "70", rrp=None),
        ]
    )
    assert (report.links, report.in_stock, report.out_of_stock, report.no_price) == (7, 5, 1, 1)
    assert (report.with_rrp, report.below_rrp, report.at_rrp, report.above_rrp) == (4, 2, 1, 1)
    assert report.below_wholesale == 1
    assert report.failing_links == 1
    assert report.avg_deviation_pct == -2.5
    assert [(d.item_id, d.deviation_pct, d.below_wholesale) for d in report.dumping] == [
        (2, -20.0, False),
        (1, -10.0, True),
    ]


def testEmptyPartnerHasNoAverage():
    report = _report([])
    assert report.links == 0 and report.avg_deviation_pct is None and report.dumping == []


def testWeeksAreContinuousAndStartOnMonday():
    assert week_start(date(2026, 12, 2)) == date(2026, 11, 30)
    rows = [
        (datetime(2026, 11, 16, tzinfo=UTC), 10, 2),
        (datetime(2026, 11, 30, tzinfo=UTC), 12, 5),
    ]
    weeks = fill_weeks(rows, date(2026, 11, 16), date(2026, 11, 30))
    assert [(w.week_start.day, w.observed, w.below_rrp) for w in weeks] == [
        (16, 10, 2),
        (23, 0, 0),
        (30, 12, 5),
    ]


def testXlsxReportHasEverySheetAndNeverWritesFormulas():
    report = _report([_row(1, "90", name='=HYPERLINK("http://evil","x")'), _row(2, "110")])
    report.weeks = fill_weeks([], date(2026, 11, 23), date(2026, 11, 30))
    wb = load_workbook(io.BytesIO(exports.partner_report_xlsx(report)))

    assert wb.sheetnames == ["Зведення", "Нижче РРЦ", "Динаміка", "Історія порушень"]
    dumping = wb["Нижче РРЦ"]
    assert dumping["B2"].value == '=HYPERLINK("http://evil","x")'
    assert dumping["B2"].data_type == "s"
    assert dumping["C2"].value == 90 and dumping["E2"].value == -10.0
    assert wb["Динаміка"].max_row == 3
    summary = {r[0]: r[1] for r in wb["Зведення"].iter_rows(min_row=2, values_only=True)}
    assert summary["Нижче РРЦ"] == 1 and summary["Середнє відхилення від РРЦ"] == "0.0%"


def testXlsxViolationsShowDurationAndOngoingBreaches():
    report = _report([])
    start = report.generated_at - timedelta(days=3)

    def violation(name, ended_at):
        return RrpViolation(1, "A1", name, Decimal("100"), Decimal("80"), -20.0, start, ended_at)

    report.violations = [
        violation("Open", None),
        violation("Closed", start + timedelta(hours=36)),
    ]
    wb = load_workbook(io.BytesIO(exports.partner_report_xlsx(report)))

    rows = list(wb["Історія порушень"].iter_rows(min_row=2, values_only=True))
    assert rows == [
        ("A1", "Open", 100, 80, -20, "2026-11-29 00:00", "триває", 3),
        ("A1", "Closed", 100, 80, -20, "2026-11-29 00:00", "2026-11-30 12:00", 1.5),
    ]


def testCsvCellsCannotStartFormulas():
    assert exports.safe_text("=1+1") == "'=1+1"
    assert exports.safe_text("@SUM(A1)") == "'@SUM(A1)"
    assert exports.safe_text("Wacom") == "Wacom"
    assert exports.safe_text(-5.0) == -5.0


def testContentDispositionKeepsNonAsciiNamesSafe():
    header = content_disposition("епіцентр_2026-12-02.csv")
    header.encode("latin-1")
    assert header.startswith('attachment; filename="2026-12-02.csv"')
    assert "filename*=UTF-8''%D0%B5%D0%BF" in header
