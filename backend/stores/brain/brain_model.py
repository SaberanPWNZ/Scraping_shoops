from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore
from classes.scraper_utils import clean_price


class BrainStore(BaseStore):
    def __init__(self, urls):
        super().__init__(shop_url='url')
        self.urls = urls
        self.all_items = []
        self.item_list = []

        for url in self.urls:
            page = Fetcher().get(url)
            items = page.css('.view-grid.tab-pane.row.br-row.br-flex.active').first
            self.all_items.append(items)

    def generate_info_wacom(self, article_from_name_dict):
        for items in self.all_items:
            if items:
                for item in items.css(
                    '.col-lg-3.col-md-4.col-sm-6.col-xs-6.product-wrapper.br-pcg-product-wrapper'
                ):
                    name = item.attrib.get('data-name')
                    price = item.attrib.get('data-price')
                    status_elem = item.css('.br-bb-buy').first
                    status = Status.not_in_stock
                    if status_elem and 'Купити' in status_elem.text:
                        status = Status.in_stock
                    article = article_from_name_dict.get(name)
                    card_item = {
                        'name': name.strip() if name else name,
                        'price': clean_price(price),
                        'article': article,
                        'status': status,
                    }
                    self.item_list.append(card_item)

        return self.item_list
