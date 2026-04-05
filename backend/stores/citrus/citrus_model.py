import re
from scrapling.fetchers import Fetcher

from classes.status import Status
from classes.store import BaseStore
from stores.citrus.citrus_info import CITRUS_WACOM_DICT, CITRUS_XP_PEN_DICT


class CitrusStore(BaseStore):
    def __init__(self, url):
        super().__init__(shop_url=url)

    def _extract_products_from_page(self, page, articles_dict):
        item_list = []
        product_links = page.css('a[href*="/graficheskie-planshety/"]')

        seen_names = set()
        for link in product_links:
            try:
                href = link.attrib.get('href', '')
                if not href or 'graficheskie-planshety' not in href:
                    continue

                text_content = link.text.strip()
                if not text_content or len(text_content) < 10:
                    continue

                if 'Wacom' not in text_content and 'XP-PEN' not in text_content and 'XP-Pen' not in text_content:
                    continue

                if text_content in seen_names:
                    continue
                seen_names.add(text_content)

                name = text_content
                article = articles_dict.get(name)

                ancestors = link.xpath('ancestor::*[contains(., "₴")]')
                price = None
                if ancestors:
                    closest = ancestors[0]
                    price_match = re.search(r'(\d[\d\s]*)\s*₴', closest.text or '')
                    if price_match:
                        price = re.sub(r'\s+', '', price_match.group(1))

                if not price:
                    continue

                item_list.append({
                    'name': name,
                    'price': price,
                    'article': article,
                    'status': Status.in_stock,
                })

            except Exception:
                continue

        return item_list

    def generate_info(self):
        item_list = []
        for i in range(1, 4):
            page = Fetcher().get(
                f'https://www.ctrs.com.ua/search/?page={i}&query=wacom',
                headers=self.headers,
            )
            item_list.extend(self._extract_products_from_page(page, CITRUS_WACOM_DICT))

        return list({item['name']: item for item in item_list}.values())

    def generate_info_xp_pen(self):
        item_list = []
        for i in range(1, 3):
            page = Fetcher().get(
                f'https://www.ctrs.com.ua/search/?page={i}&query=xp-pen',
                headers=self.headers,
            )
            item_list.extend(self._extract_products_from_page(page, CITRUS_XP_PEN_DICT))

        return list({item['name']: item for item in item_list}.values())
