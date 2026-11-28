from app.services.scraping.shops.base import HtmlShopStrategy


class RozetkaStrategy(HtmlShopStrategy):
    # JSON-LD holds the page's own offer (matched by URL) and the strikethrough price; the other
    # offers belong to other sellers or products, and priceSpecification holds the card price.
    name = "rozetka"
    domains = ("rozetka.com.ua",)
