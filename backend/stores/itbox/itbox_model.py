from scrapling.fetchers import Fetcher

from classes.store import BaseStore
from stores.itbox.itbox_info import ITBOX_HEADERS
from classes.scraper_utils import get_article_from_title


class ItboxStore(BaseStore):
    def __init__(self, urls):
        super().__init__(shop_url='https://www.itbox.ua/ua/search/?Search=wacom')
        self.all_items = []
        self.urls = urls
        self.item_list = []
        for url in self.urls:
            page = Fetcher().get(url, headers=ITBOX_HEADERS)
            catalog_content = page.css('div.products').first
            if catalog_content:
                self.all_items.append(catalog_content)
            else:
                print(f'No filtered-items found on page: {url}')

    def generate_info(self):
        for items in self.all_items:
            if items:
                for item in items.css('.stuff.left'):
                    price_elem = item.css('.stuff-price__digits').first
                    name_elem = item.css('div.stuff-desc a.to_product').first

                    price = (
                        price_elem.text.strip().split('₴')[0].strip().replace(' ', '')
                        if price_elem else None
                    )
                    name = name_elem.text.strip().replace('(2021)', '') if name_elem else None

                    self.item_list.append({
                        'name': name,
                        'price': price,
                        'article': get_article_from_title(name),
                    })

        return self.item_list

    def compare_all_data(cls, partner_list, articles_list, price_field='price'):
        missing_items = []
        for elem in partner_list:
            name = elem['name']
            price_partner = int(elem['price']) if elem['price'] is not None else 1
            article = articles_list.get(name)
            item = Item.objects.filter(article=article).first()

            if item:
                item_price = int(getattr(item, price_field))

                if price_partner == item_price:
                    missing_items.append(f'✅ {article} - Ціна партнера: {price_partner} грн, РРЦ: {item_price} грн')
                elif price_partner < item_price:
                    missing_items.append(
                        f'🛑 {article} - Ціна нижча за РРЦ: {price_partner} грн, РРЦ: {item_price} грн'
                    )
                elif price_partner > item_price:
                    missing_items.append(
                        f'⚠️ {article} - Ціна вища за РРЦ: {price_partner} грн, РРЦ: {item_price} грн'
                    )
            else:
                missing_items.append(f'🔍 {name} не знайдено в базі данних')

        sorted_items = sorted(missing_items, key=lambda x: (not x.startswith('✅'), x))
        return sorted_items
