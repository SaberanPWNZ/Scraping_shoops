from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore


class CanStore(BaseStore):
    def __init__(self, urls):
        super().__init__(shop_url='')
        self.all_items = []
        self.urls = urls

        for url in self.urls:
            page = Fetcher().get(url)
            catalog_content = page.css('.group-product-wrap.catalog-tile').first
            if catalog_content:
                self.all_items.append(catalog_content)
            else:
                print(f'No filtered-items found on page: {url}')

    def generate_info_with_using_articles_dict(self, get_article_from_dict):
        item_list = []
        for items in self.all_items:
            if items:
                for item in items.css('.catalog__item'):
                    price_elem = item.css('.item__price').first
                    name_elem = item.css('a.info__name').first
                    status_elem = item.css('.status.status-in_stock').first

                    price = (
                        price_elem.text.strip().split('₴')[0].strip().replace(' ', '').strip('грн')
                        if price_elem else None
                    )
                    name = name_elem.text.strip() if name_elem else None
                    status = Status.in_stock if status_elem else Status.not_in_stock
                    if not status_elem:
                        price = None

                    item_list.append({
                        'name': name,
                        'price': price,
                        'article': get_article_from_dict.get(name),
                        'status': status,
                    })

        return item_list
