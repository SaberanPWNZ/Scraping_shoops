from scrapling.fetchers import PlaywrightFetcher

from classes.status import Status
from classes.store import BaseStore


class FStore(BaseStore):
    def __init__(self, shop_url):
        super().__init__(shop_url)

    def generate_info(self, url, articles_dict):
        item_list = []
        page = PlaywrightFetcher().fetch(url)
        for item in page.css('.catalog_item'):
            try:
                name_elem = item.css('.title').first
                price_elem = item.css('.price').first
                status_elem = item.css('.price_info_out_of_stock').first

                name = name_elem.text if name_elem else None
                article = articles_dict.get(name)

                price_text = price_elem.text.replace(' ', '') if price_elem else ''
                prices = [p.strip('₴') for p in price_text.split() if p.strip()]
                if len(prices) == 2:
                    correct_price = prices[1]
                elif len(prices) == 1:
                    correct_price = prices[0]
                else:
                    correct_price = None

                item_list.append({
                    'name': name,
                    'price': correct_price if correct_price != 'немаєвнаявності' else 0,
                    'article': article,
                    'status': Status.not_in_stock if status_elem else Status.in_stock,
                })
            except Exception as e:
                print(f'Ошибка при обработке элемента: {e}')

        return item_list
