from typing import List

from app.services.scraping.rate_limiter import domain_of
from app.services.scraping.shops.base import ShopStrategy
from app.services.scraping.shops.comfy import ComfyStrategy
from app.services.scraping.shops.exe_ua import ExeUaStrategy
from app.services.scraping.shops.foxtrot import FoxtrotStrategy
from app.services.scraping.shops.generic import GenericStrategy
from app.services.scraping.shops.ktc import KtcStrategy
from app.services.scraping.shops.moyo import MoyoStrategy
from app.services.scraping.shops.parser_ua import ParserUaStrategy
from app.services.scraping.shops.rozetka import RozetkaStrategy
from app.services.scraping.shops.telemart import TelemartStrategy
from app.services.scraping.shops.wo import WoStrategy

_STRATEGIES: List[ShopStrategy] = [
    ComfyStrategy(),
    FoxtrotStrategy(),
    MoyoStrategy(),
    ParserUaStrategy(),
    ExeUaStrategy(),
    WoStrategy(),
    RozetkaStrategy(),
    TelemartStrategy(),
    KtcStrategy(),
]
_GENERIC = GenericStrategy()


def get_strategy(url: str) -> ShopStrategy:
    domain = domain_of(url)
    for strategy in _STRATEGIES:
        if strategy.matches(domain):
            return strategy
    return _GENERIC


def get_strategy_by_name(name: str) -> ShopStrategy:
    for strategy in [*_STRATEGIES, _GENERIC]:
        if strategy.name == name:
            return strategy
    raise KeyError(name)
