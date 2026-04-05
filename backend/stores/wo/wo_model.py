from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore
from classes.scraper_utils import get_article_from_title, clean_price


class WoStore(BaseStore):
    def __init__(self, urls):
        super().__init__(shop_url='https://wo.ua/ua/search/?q=wacom&page=1')
        self.urls = urls
        self.all_items = []

        for url in self.urls:
            page = Fetcher().get(url)
            catalog_content = page.css('.filtered-items').first
            if catalog_content:
                self.all_items.append(catalog_content)
            else:
                print(f'No filtered-items found on page: {url}')

    def generate_info(self, articles_dict):
        self.item_list = []
        try:
            for items in self.all_items:
                for item in items.css('div.product-item.ecom_item'):
                    price_elem = item.css('div.product-item__bottom-price-new').first
                    status_elem = item.css('.product-item__bottom-cart').first
                    name_elem = item.css('a.product-item__name').first

                    if price_elem and name_elem:
                        name = name_elem.text.strip()
                        article_elem = articles_dict.get(name)
                        price = price_elem.text.strip().replace('.00', '')

                        self.item_list.append({
                            'name': name,
                            'price': clean_price(price),
                            'article': article_elem if article_elem else None,
                            'status': Status.in_stock if status_elem else Status.not_in_stock,
                        })
        except Exception as e:
            print(f'An error occurred: {e}')
            return []
        return self.item_list
