import requests
from bs4 import BeautifulSoup

from Classes.status import Status
from Classes.store import BaseStore
from stores.Foxtrot.foxtrot_info import FOXTROT_ARTICLES
from Classes.scraper_utils import get_article_from_title


class FoxtrotStore(BaseStore):
    def __init__(self, url):
        super().__init__(
            shop_url='https://www.foxtrot.com.ua/uk/shop/graficheskie_plansheti_wacom.html'

        )
        self.response = requests.get(url=url, timeout=10)
        self.bs = BeautifulSoup(self.response.text, 'lxml')
        self.all_items = self.bs.find(class_='listing').find(class_='listing__body-wrap image-switch')
        self.item_list = []

    def generate_info(self, articles_dict):
        try:
            if self.all_items:
                for item in self.all_items.find_all('article'):
                    price = item.find_next('div', class_="card-price")
                    name = item.find_next(class_='card__title')
                    status_elem = item.find_next(class_='button card__buttons-row buy-button product-buy-button')
                    if price is None or name is None:
                        continue

                    price = price.text.strip().replace(" ", "").replace("₴", "")
                    name = name.get('title')
                    article_elem = articles_dict.get(name)
                    if status_elem:
                        status = Status.in_stock
                    else:
                        status = Status.not_in_stock
                    card_item = {
                        'name': name,
                        'price': price,
                        'article': article_elem if article_elem else get_article_from_title(name),
                        'status': status
                        }
                    self.item_list.append(card_item)
            else:
                print('self.all_items error.')

        except Exception as e:
            print(f'page error: {e}')
        return self.item_list

    def compare_data_xp_pen(self, partner_list,  price_field='price_rrp'):

        missing_items = []

        for elem in partner_list:
            name = elem['name']
            price_partner = int(elem['price']) if elem['price'] is not None else price_partner == 1
            article = FOXTROT_ARTICLES.get(name)

            if article:
                item = Item.objects.filter(Q(article=article)).first()

                if item:
                    item_price = int(item.price.decode('utf-8')) if isinstance(item.price, bytes) else int(item.price)

                    if price_partner == item_price:
                        missing_items.append(f'✅{article} - Ціна партнера- {price_partner} грн, РРЦ {item_price} грн')

                    if price_partner < item_price:
                        missing_items.append(
                            f'🛑 Ціна нижча за РРЦ {article} - {price_partner} грн, Ціна РРЦ = {item_price} грн')

                    if price_partner > item_price:
                        missing_items.append(
                            f'⚠️ Ціна вища за РРЦ {article} - {price_partner} грн, Ціна РРЦ = {item_price} грн')

                else:
                    missing_items.append(f'🔍 {name} не знайдено в базі данних')
            else:
                missing_items.append(f'🔍 {name} не знайдено в базі данних')
        sorted_items = sorted(missing_items, key=lambda x: (not x.startswith('✅'), x))
        return sorted_items

