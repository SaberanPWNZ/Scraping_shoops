import logging

from scrapling.fetchers import PlaywrightFetcher

from classes.status import Status
from classes.store import BaseStore
from classes.scraper_utils import clean_price

logger = logging.getLogger(__name__)


class RozetkaStore(BaseStore):
    def __init__(self):
        super().__init__(
            shop_url='https://rozetka.com.ua/ua/grafic-tablets/c83199/producer=wacom;seller=rozetka_only/'
        )
        self.item_list = []

    def generate_info(self, url, articles_dict):
        page = PlaywrightFetcher().fetch(url)
        items = page.css('.goods-tile')

        if not items:
            logger.warning('Товары не найдены на странице.')

        for item in items:
            try:
                title_elem = item.css('.product-link.goods-tile__heading').first
                title_text = title_elem.text.strip() if title_elem else ''
                article = articles_dict.get(title_text, '')

                price_elem = item.css('.goods-tile__price-value').first
                price_old_elem = item.css('.goods-tile__price--old').first

                status_elem = item.css('.goods-tile__availability').first
                status = Status.in_stock
                if status_elem and 'Немає в наявності' in status_elem.text:
                    status = Status.not_in_stock

                price_raw = 'N/A'
                if price_elem:
                    price_raw = price_elem.text
                elif price_old_elem:
                    price_raw = price_old_elem.text

                self.item_list.append({
                    'name': title_text,
                    'price': clean_price(price_raw) if price_raw != 'N/A' else price_raw,
                    'article': article,
                    'status': status,
                })
            except Exception as e:
                logger.error(f'Ошибка при обработке элемента: {e}')

        return self.item_list
