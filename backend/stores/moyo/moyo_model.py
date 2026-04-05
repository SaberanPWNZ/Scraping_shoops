from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore
from stores.itbox.itbox_info import ITBOX_HEADERS
from classes.scraper_utils import clean_price, get_article_from_title


class MoyoStore(BaseStore):
    def __init__(self, urls):
        super().__init__(shop_url='https://www.moyo.ua/ua/acsessor/acsessor_for_comp/manipulators/wacom/?page=1')
        self.urls = urls
        self.all_items = []
        self.item_list = []

        for url in self.urls:
            page = Fetcher().get(url, headers=ITBOX_HEADERS)
            catalog = page.css('.catalog_content').first
            items = catalog.css('.catalog_products.js-products-list').first if catalog else None
            self.all_items.append(items)

    def generate_info_from_moyo(self):
        for items in self.all_items:
            if items:
                for item in items.css('div.product-card.goods-item.add-data.ga-item'):
                    name_elem = item.css('span.product-card_title_tooltip').first
                    name = name_elem.text if name_elem else None

                    price_elem = item.css('div.product-card_price_current').first
                    price = (
                        clean_price(price_elem.text.strip().replace(' ', '').replace('₴', ''))
                        if price_elem else None
                    )

                    status_elem = item.css('.buy-btn.btn.btn--green.js-product-modal-close.js-buy').first
                    status = Status.in_stock if status_elem else Status.not_in_stock

                    self.item_list.append({
                        'name': name,
                        'price': price,
                        'article': get_article_from_title(name).strip() if name else None,
                        'status': status,
                    })
        return self.item_list
