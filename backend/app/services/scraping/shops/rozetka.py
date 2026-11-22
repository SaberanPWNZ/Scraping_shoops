from app.services.scraping.shops.base import HtmlShopStrategy


class RozetkaStrategy(HtmlShopStrategy):
    """JSON-LD carries the page's own offer (matched by URL) and the strikethrough price.

    The offers list also holds other sellers and other products, and priceSpecification holds
    the Rozetka-card price; none of those are the shop price. See tests/fixtures/shops/rozetka.
    """

    name = "rozetka"
    domains = ("rozetka.com.ua",)
