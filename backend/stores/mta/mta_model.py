from scrapling.fetchers import PlaywrightFetcher

from classes.status import Status
from classes.store import BaseStore
from classes.scraper_utils import clean_price


class MtaStore(BaseStore):
    def __init__(self):
        super().__init__(shop_url='https://mta.ua/search/manufacturers_wacom/page=2?search=wacom')
        self.item_list = []

    def scrape_items(self, manufactures_part_of_url, url_query_part, url_pages_count, articles_dict):
        final_items_list = []
        base_url = f'https://mta.ua/search/manufacturers_{manufactures_part_of_url}/page='

        for i in range(1, url_pages_count + 1):
            url = f'{base_url}{i}?search={url_query_part}'
            try:
                page = PlaywrightFetcher().fetch(url)
                items = page.css('div.products__item')
                if not items:
                    continue

                for item in items:
                    try:
                        name_elem = item.css('.products__item_caption .products__item_name').first
                        name = name_elem.text.strip() if name_elem else None

                        price_elem = item.css('.products__item_price').first
                        price = (
                            price_elem.text.strip('₴').replace(' ', '').strip()
                            if price_elem else None
                        )

                        status_elem = item.css('.products__item_btn_text').first
                        status = Status.in_stock if status_elem else Status.not_in_stock

                        final_items_list.append({
                            'name': name,
                            'price': clean_price(price),
                            'article': articles_dict.get(name),
                            'status': status,
                        })
                    except Exception as e:
                        print(e)
            except Exception as e:
                print(e)

        return final_items_list
