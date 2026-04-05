from classes.store import BaseStore
from stores.ktc.locators import KtcLocator
from classes.scraper_utils import custom_article_extractor, clean_price
from typing import List, Dict, Any


class KtcStore(BaseStore):
    def __init__(self, url):
        super().__init__(shop_url=url)

    def generate_info_xp_pen(self, partner_dict: dict) -> List[Dict[str, Any]]:
        return self._generate_info_with_articles(
            title_locator=KtcLocator.ITEM_TITLE,
            price_locator=KtcLocator.ITEM_PRICE,
            status_locator=KtcLocator.ITEM_STATUS,
            article_extractor=lambda name: custom_article_extractor(name, partner_dict),
            price_extractor=lambda elem: min(
                [
                    p for p in [
                        clean_price(pe.text)
                        for pe in elem.css(f'.{KtcLocator.ITEM_PRICE}')
                    ]
                    if p is not None
                ],
                default=None,
            ),
        )
