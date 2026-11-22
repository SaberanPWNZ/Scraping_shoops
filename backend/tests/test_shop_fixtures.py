"""Golden tests: real saved product pages must keep parsing to the same price.

Add a page with `python -m scripts.save_shop_fixture <url>` (or `--html saved.html --url <url>`),
check the generated .json by hand, and commit both files.
"""

import json
from pathlib import Path

import pytest

from app.services.scraping.product_scraper import ProductScraper
from app.services.scraping.shops.registry import get_strategy

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "shops"
CASES = sorted(FIXTURES_DIR.glob("*/*.json"))


@pytest.mark.parametrize("case_path", CASES, ids=[f"{p.parent.name}/{p.stem}" for p in CASES])
def testSavedShopPageParsesToExpectedValues(case_path):
    case = json.loads(case_path.read_text())
    html = case_path.with_suffix(".html").read_text(encoding="utf-8")
    strategy = get_strategy(case["url"])

    result = strategy.extract(ProductScraper(), html)

    assert result is not None, f"{strategy.name}: nothing extracted from {case_path.name}"
    expected = case["expected"]
    assert result.price == expected["price"]
    if "rrp_price" in expected:
        assert result.rrp_price == expected["rrp_price"]
    if "availability" in expected:
        assert result.availability == expected["availability"]
    if "title_contains" in expected:
        assert expected["title_contains"] in result.title


def testFixtureCasesHaveMatchingHtml():
    for case_path in CASES:
        assert case_path.with_suffix(".html").exists(), f"missing HTML for {case_path}"
