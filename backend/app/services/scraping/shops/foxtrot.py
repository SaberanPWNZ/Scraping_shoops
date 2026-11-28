from app.services.scraping.shops.base import RedirectMeansSoldOutStrategy


class FoxtrotStrategy(RedirectMeansSoldOutStrategy):
    name = "foxtrot"
    domains = ("foxtrot.com.ua",)
