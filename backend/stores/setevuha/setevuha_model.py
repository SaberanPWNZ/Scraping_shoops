import requests
from bs4 import BeautifulSoup

from classes.status import Status
from classes.store import BaseStore
from classes.scraper_utils import get_article_from_title


class SetevuhaStore(BaseStore):
    def __init__(self, shop_url='https://setevuha.com.ua/ru/brands/wacom/'):
        super().__init__(shop_url)
        self.soup = self.get_soup()
        self.item_list = []

    def get_soup(self):
        response = requests.get('https://setevuha.com.ua/ru/brands/wacom/', verify=False)
        response.raise_for_status()
        return BeautifulSoup(response.text, 'lxml')

    def generate_info(self):
        product_cards = self.soup.select('.card')
        
        for item in product_cards:
            try:
                price_elem = item.select_one('.price')
                name_elem = item.select_one('.card-title')
                
                if not name_elem:
                    continue
                
                name = name_elem.text.strip()
                if 'Wacom' not in name and 'wacom' not in name.lower():
                    continue
                
                price = None
                if price_elem:
                    price = price_elem.text.strip().split('₴')[0].strip().replace(' ', '')
                
                article = get_article_from_title(name)
                if name == 'Графический планшет Wacom (PTH460KOB)':
                    article = 'PTH460K0B'
                
                status = Status.in_stock if price else Status.not_in_stock

                card_item = {
                    'name': name,
                    'price': price,
                    'article': article,
                    'status': status
                }
                self.item_list.append(card_item)
            except Exception:
                continue

        return self.item_list



