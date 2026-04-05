from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore
from stores.itbox.itbox_info import ITBOX_HEADERS
from classes.scraper_utils import get_article_from_title, clean_price


class PortativStore(BaseStore):
    def __init__(self, url):
        super().__init__(shop_url='https://portativ.ua/ua/catalogsearch/result/?q=wacom')
        self.item_list = []
        page = Fetcher().get(url, headers=ITBOX_HEADERS)
        self.all_items = page.css('.product-catalog.catalog-mode-grid').first

    def generate_info(self):
        try:
            for item in self.all_items.css('.cataloglist-item-container.catalog-product-card-grid'):
                price_elem = item.css('.price').first
                name_elem = item.css('.cataloggrid-item-name-block').first
                status_elem = item.css('.availability.in-stock').first

                price = (
                    price_elem.text.strip().split('₴')[0].strip().replace(' ', '')
                    if price_elem else None
                )
                name = name_elem.text.strip() if name_elem else None

                if name:
                    self.item_list.append({
                        'name': name,
                        'price': clean_price(price),
                        'article': get_article_from_title(name),
                        'status': Status.in_stock if status_elem else Status.not_in_stock,
                    })
        except Exception as ex:
            return str(ex)

        return self.item_list
