from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore
from stores.foxtrot.foxtrot_info import FOXTROT_ARTICLES
from classes.scraper_utils import get_article_from_title


class FoxtrotStore(BaseStore):
    def __init__(self, url):
        super().__init__(shop_url='https://www.foxtrot.com.ua/uk/shop/graficheskie_plansheti_wacom.html')
        page = Fetcher().get(url, timeout=10)
        listing = page.css('.listing').first
        self.all_items = listing.css('.listing__body-wrap.image-switch').first if listing else None
        self.item_list = []

    def generate_info(self, articles_dict):
        try:
            if self.all_items:
                for item in self.all_items.css('article'):
                    price_elem = item.css('div.card-price').first
                    name_elem = item.css('.card__title').first
                    status_elem = item.css('.button.card__buttons-row.buy-button.product-buy-button').first
                    if price_elem is None or name_elem is None:
                        continue

                    price = price_elem.text.strip().replace(' ', '').replace('₴', '')
                    name = name_elem.attrib.get('title')
                    article_elem = articles_dict.get(name)
                    status = Status.in_stock if status_elem else Status.not_in_stock
                    self.item_list.append({
                        'name': name,
                        'price': price,
                        'article': article_elem if article_elem else get_article_from_title(name),
                        'status': status,
                    })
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

