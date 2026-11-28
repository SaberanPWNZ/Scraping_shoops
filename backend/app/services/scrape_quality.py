from collections import Counter, defaultdict
from decimal import Decimal
from typing import Dict, Iterable, List

from app.core.config import settings
from app.services.scraping.product_scraper import FALLBACK_EXTRACTORS


def _unknown_status(links: list) -> List[str]:
    seen = [link for link in links if link.last_availability]
    unknown = sum(1 for link in seen if link.last_availability == "unknown")
    if (
        seen
        and unknown >= settings.SCRAPE_QUALITY_MIN_LINKS
        and unknown / len(seen) >= settings.SCRAPE_QUALITY_UNKNOWN_RATIO
    ):
        return [f"наявність не розпізнано: {unknown} з {len(seen)}"]
    return []


def _fallback_extractor(links: list) -> List[str]:
    counts = Counter(link.last_extractor for link in links if link.last_extractor)
    if not counts:
        return []
    usual, _ = counts.most_common(1)[0]
    if usual in FALLBACK_EXTRACTORS:
        return []
    fallback = sum(n for name, n in counts.items() if name in FALLBACK_EXTRACTORS)
    total = sum(counts.values())
    if (
        fallback >= settings.SCRAPE_QUALITY_MIN_LINKS
        and fallback / total >= settings.SCRAPE_QUALITY_FALLBACK_RATIO
    ):
        return [f"запасний розбір сторінки ({usual} → css/meta): {fallback} з {total}"]
    return []


def _shared_prices(prices: list) -> List[str]:
    rrps_by_price: Dict[Decimal, list] = defaultdict(list)
    for price, _, rrp in prices:
        if price and rrp:
            rrps_by_price[price].append(rrp)
    found = []
    for price, rrps in sorted(rrps_by_price.items()):
        if (
            len(rrps) >= settings.SCRAPE_QUALITY_SHARED_PRICE_ITEMS
            and max(rrps) / min(rrps) >= settings.SCRAPE_QUALITY_SHARED_PRICE_RRP_SPREAD
        ):
            found.append(f"однакова ціна {price:.0f} ₴ у {len(rrps)} товарів з різною РРЦ")
    return found


def _rrp_outliers(prices: list) -> List[str]:
    low, high = settings.SCRAPE_QUALITY_RRP_RANGE_LOW, settings.SCRAPE_QUALITY_RRP_RANGE_HIGH
    checked = [(float(p), float(rrp)) for p, available, rrp in prices if available and p and rrp]
    outside = sum(1 for p, rrp in checked if not low * rrp <= p <= high * rrp)
    if (
        checked
        and outside >= settings.SCRAPE_QUALITY_MIN_LINKS
        and outside / len(checked) >= settings.SCRAPE_QUALITY_RRP_OUTLIER_RATIO
    ):
        return [f"ціна далеко від РРЦ: {outside} з {len(checked)} товарів у наявності"]
    return []


def summarize_extraction_quality(
    links_by_shop: Dict[str, list], price_rows: Iterable[tuple]
) -> List[dict]:
    prices_by_shop: Dict[str, list] = defaultdict(list)
    for shop, price, available, rrp in price_rows:
        prices_by_shop[shop].append((price, available, rrp))

    problems = []
    for shop in sorted(set(links_by_shop) | set(prices_by_shop)):
        links = links_by_shop.get(shop, [])
        prices = prices_by_shop.get(shop, [])
        signs = (
            _unknown_status(links)
            + _fallback_extractor(links)
            + _shared_prices(prices)
            + _rrp_outliers(prices)
        )
        if signs:
            problems.append({"shop": shop, "signs": signs})
    return problems
