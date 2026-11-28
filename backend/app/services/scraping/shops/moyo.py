from app.services.scraping.shops.base import RedirectMeansSoldOutStrategy


class MoyoStrategy(RedirectMeansSoldOutStrategy):
    name = "moyo"
    domains = ("moyo.ua",)
