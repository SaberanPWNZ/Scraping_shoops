"""Save a product page as a golden test fixture.

    python -m scripts.save_shop_fixture https://rozetka.com.ua/ua/.../p123/
    python -m scripts.save_shop_fixture --url https://rozetka.com.ua/ua/.../p123/ --html page.html

The second form uses a page saved from the browser (Ctrl+S), for shops that block the server.
The generated .json holds what the parser extracts today: check it against the real page.
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

from app.services.scraping.product_scraper import ProductScraper
from app.services.scraping.shops.base import HtmlShopStrategy
from app.services.scraping.shops.registry import get_strategy

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "shops"


def _case_name(url: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", url.lower().split("://", 1)[-1]).strip("-")
    return slug[-60:].strip("-")


async def _fetch(strategy: HtmlShopStrategy, url: str) -> str:
    scraper = ProductScraper()
    html = await strategy.fetch_html(scraper, url)
    if not html:
        failure = scraper.last_failure
        sys.exit(f"Could not fetch {url}: {failure.detail if failure else 'unknown error'}")
    return html


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("url", nargs="?")
    parser.add_argument("--url", dest="url_opt")
    parser.add_argument("--html", type=Path, help="page saved from the browser")
    parser.add_argument("--name", help="fixture file name (default: from URL)")
    args = parser.parse_args()

    url = args.url or args.url_opt
    if not url:
        parser.error("url is required")

    strategy = get_strategy(url)
    if not isinstance(strategy, HtmlShopStrategy):
        sys.exit(f"{strategy.name} does not parse a single HTML page; fixtures are not supported")

    html = (
        args.html.read_text(encoding="utf-8") if args.html else asyncio.run(_fetch(strategy, url))
    )
    result = strategy.extract(ProductScraper(), html)
    if not result:
        print(f"WARNING: {strategy.name} extracted nothing; fill in 'expected' by hand")

    shop_dir = FIXTURES_DIR / strategy.name.replace("/", "_")
    shop_dir.mkdir(parents=True, exist_ok=True)
    name = args.name or _case_name(url)
    (shop_dir / f"{name}.html").write_text(html, encoding="utf-8")
    case = {
        "url": url,
        "expected": {
            "price": result.price if result else None,
            "rrp_price": result.rrp_price if result else None,
            "availability": result.availability if result else None,
            "title_contains": (result.title[:40] if result else ""),
        },
    }
    case_path = shop_dir / f"{name}.json"
    case_path.write_text(json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Saved {case_path}")
    print(json.dumps(case["expected"], ensure_ascii=False, indent=2))
    print("Check these values against the real page before committing.")


if __name__ == "__main__":
    main()
