from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore
from classes.scraper_utils import get_article_from_title


class SetevuhaStore(BaseStore):
    def __init__(self, shop_url='https://setevuha.com.ua/ru/brands/wacom/'):
        super().__init__(shop_url)
        self.item_list = []
        self._page = Fetcher().get('https://setevuha.com.ua/ru/brands/wacom/', verify=False)

    def generate_info(self):
        for item in self._page.css('.card'):
            try:
                price_elem = item.css('.price').first
                name_elem = item.css('.card-title').first

                if not name_elem:
                    continue

                name = name_elem.text.strip()
                if 'wacom' not in name.lower():
                    continue

                price = (
                    price_elem.text.strip().split('₴')[0].strip().replace(' ', '')
                    if price_elem else None
                )

                article = get_article_from_title(name)
                if name == 'Графический планшет Wacom (PTH460KOB)':
                    article = 'PTH460K0B'

                self.item_list.append({
                    'name': name,
                    'price': price,
                    'article': article,
                    'status': Status.in_stock if price else Status.not_in_stock,
                })
            except Exception:
                continue

        return self.item_list



