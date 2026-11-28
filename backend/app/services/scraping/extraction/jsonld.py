import json
import logging

from scrapling import Selector

from app.services.scraping.models import ScrapedProduct
from app.services.scraping.normalize import clean_price, normalize_availability

logger = logging.getLogger(__name__)

_LIST_PRICE_TYPES = frozenset(
    {
        "https://schema.org/listprice",
        "https://schema.org/msrp",
        "https://schema.org/strikethroughprice",
        "strikethroughprice",
        "listprice",
        "msrp",
    }
)


def extract_jsonld(html: str) -> ScrapedProduct | None:
    try:
        for node in product_nodes(Selector(html)):
            try:
                product = _product_from_node(node)
            except AttributeError:
                continue
            if product:
                return product
    except Exception as exc:
        logger.error("JSON-LD extraction failed: %s", exc)
    return None


def product_nodes(page: Selector):
    for script in page.css('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.text)
        except (json.JSONDecodeError, TypeError):
            continue
        candidates = data.get("@graph", [data]) if isinstance(data, dict) else data
        if not isinstance(candidates, list):
            candidates = [candidates]
        for node in candidates:
            if isinstance(node, dict) and "productgroup" in node_types(node):
                node = _offered_variant(node)
            if isinstance(node, dict) and "product" in node_types(node):
                yield node


def node_types(node: dict) -> set:
    kind = node.get("@type")
    return {str(k).lower() for k in (kind if isinstance(kind, list) else [kind]) if k}


def _offered_variant(group: dict) -> dict | None:
    # Only the variant shown on the page carries offers; the other variants are bare links.
    for variant in group.get("hasVariant") or []:
        if isinstance(variant, dict) and variant.get("offers"):
            return {"@type": "Product", "name": group.get("name"), **variant}
    return None


def _pick_offer(offers: list, product_url: str | None) -> dict | None:
    # The page's own offer, not the cheapest: marketplaces list other sellers and products too.
    offers = [o for o in offers if isinstance(o, dict)]
    if not offers:
        return None
    if product_url:
        key = product_url.strip().rstrip("/")
        for offer in offers:
            if str(offer.get("url") or "").strip().rstrip("/") == key:
                return offer
    in_stock = [o for o in offers if "instock" in str(o.get("availability", "")).lower()]
    return (in_stock or offers)[0]


def _price_specs(offer: dict) -> list[tuple[bool, float | None]]:
    specs = offer.get("priceSpecification", [])
    if isinstance(specs, dict):
        specs = [specs]
    if not isinstance(specs, list):
        return []
    return [
        (
            (spec.get("priceType") or "").lower().rstrip("/") in _LIST_PRICE_TYPES,
            clean_price(spec.get("price")),
        )
        for spec in specs
        if isinstance(spec, dict)
    ]


def _aggregate_prices(offers: dict, product_url: str | None) -> tuple[float | None, dict]:
    nested = offers.get("offers")
    best = _pick_offer(nested, product_url) if isinstance(nested, list) else None
    if best:
        return clean_price(best.get("price")), {**offers, **best}
    return clean_price(offers.get("lowPrice")), offers


def _offer_prices(offer: dict) -> tuple[float | None, float | None]:
    price = clean_price(offer.get("price"))
    specs = _price_specs(offer)
    rrp = None
    if price is None:
        sale = next((p for is_list, p in specs if not is_list and p is not None), None)
        listed = next((p for is_list, p in specs if is_list and p is not None), None)
        if sale is not None:
            price = sale
            if listed and listed > sale:
                rrp = listed
        elif listed is not None:
            price = listed
    else:
        rrp = next((p for is_list, p in specs if p and (is_list or p > price)), None)

    if rrp is None:
        high = clean_price(offer.get("highPrice"))
        if high and price and high > price:
            rrp = high
    return price, rrp


def _first_image(node: dict) -> str | None:
    image = node.get("image")
    if isinstance(image, list):
        image = image[0]
    if isinstance(image, dict):
        image = image.get("url") or image.get("@id")
    return str(image) if image else None


def _product_from_node(node: dict) -> ScrapedProduct | None:
    title = node.get("name") or ""
    if not title:
        return None

    price = rrp = availability = None
    offers = node.get("offers")
    if isinstance(offers, list):
        offers = _pick_offer(offers, node.get("url"))
    if isinstance(offers, dict):
        if "aggregateoffer" in node_types(offers):
            price, offers = _aggregate_prices(offers, node.get("url"))
        else:
            price, rrp = _offer_prices(offers)
        availability = normalize_availability(offers.get("availability", ""))

    ean = node.get("gtin") or node.get("gtin13") or node.get("gtin8")
    article = node.get("sku") or node.get("mpn") or node.get("productID")
    description = node.get("description", "")
    if isinstance(description, list):
        description = description[0] if description else ""

    return ScrapedProduct(
        title=str(title).strip(),
        price=price,
        rrp_price=rrp,
        article=str(article).strip() if article else None,
        ean=str(ean).strip() if ean else None,
        availability=availability,
        image_url=_first_image(node),
        description=str(description)[:500] if description else None,
        raw_data=node,
    )
