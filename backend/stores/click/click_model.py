from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore


class ClickStore(BaseStore):
    def __init__(self, url):
        super().__init__(shop_url='https://click.ua/shop/search?q=wacom')
        self.item_list = []
        page = Fetcher().get(url)
        self.all_items = page.css('.catalog__row').first

    def generate_info(self, article_dict):
        try:
            item_dict = {}
            for item in self.all_items.css('.product'):
                price_elem = item.css('.product__price').first
                price_b = price_elem.css('b.b').first if price_elem else None
                name_elem = item.css('.product__title').first
                status_elem = item.css('[class*="green"]').first

                price = (
                    price_b.text.strip().split('₴')[0].strip().replace(' ', '')
                    if price_b else None
                )
                name = name_elem.text.strip() if name_elem else None
                status = Status.in_stock if status_elem else Status.not_in_stock

                if not name:
                    continue

                card_item = {
                    'name': name,
                    'price': price,
                    'article': article_dict.get(name),
                    'status': status,
                }

                if name in item_dict:
                    if status == Status.in_stock:
                        item_dict[name] = card_item
                else:
                    item_dict[name] = card_item

            self.item_list = list(item_dict.values())
        except Exception as ex:
            return str(ex)

        return self.item_list
