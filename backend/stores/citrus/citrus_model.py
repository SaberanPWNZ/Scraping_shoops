import re
import requests
from bs4 import BeautifulSoup

from classes.status import Status
from classes.store import BaseStore, Scraper
from stores.citrus.citrus_info import CITRUS_WACOM_DICT, CITRUS_XP_PEN_DICT


class CitrusStore(BaseStore):
    def __init__(self, url):
        super().__init__(shop_url=url)
        self.scraper = Scraper()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        }

    def _extract_products_from_page(self, soup, articles_dict):
        item_list = []
        product_links = soup.select('a[href*="/graficheskie-planshety/"]')
        
        seen_names = set()
        for link in product_links:
            try:
                href = link.get('href', '')
                if not href or 'graficheskie-planshety' not in href:
                    continue
                    
                text_content = link.get_text(strip=True)
                if not text_content or len(text_content) < 10:
                    continue
                    
                if 'Wacom' not in text_content and 'XP-PEN' not in text_content and 'XP-Pen' not in text_content:
                    continue
                
                if text_content in seen_names:
                    continue
                seen_names.add(text_content)
                
                name = text_content
                article = articles_dict.get(name)
                
                parent = link.find_parent()
                for _ in range(5):
                    if parent is None:
                        break
                    price_text = parent.get_text()
                    price_match = re.search(r'(\d[\d\s]*)\s*₴', price_text)
                    if price_match:
                        price = re.sub(r'\s+', '', price_match.group(1))
                        break
                    parent = parent.find_parent()
                else:
                    price = None
                
                if not price:
                    continue
                
                status = Status.in_stock
                
                card_item = {
                    'name': name,
                    'price': price,
                    'article': article,
                    'status': status
                }
                item_list.append(card_item)
                
            except Exception:
                continue
        
        return item_list

    def generate_info(self):
        item_list = []
        for i in range(1, 4):
            response = requests.get(
                f'https://www.ctrs.com.ua/search/?page={i}&query=wacom',
                headers=self.headers
            )
            soup = BeautifulSoup(response.text, 'lxml')
            items = self._extract_products_from_page(soup, CITRUS_WACOM_DICT)
            item_list.extend(items)
        
        unique_items = {item['name']: item for item in item_list}.values()
        return list(unique_items)

    def generate_info_xp_pen(self):
        item_list = []
        for i in range(1, 3):
            response = requests.get(
                f'https://www.ctrs.com.ua/search/?page={i}&query=xp-pen',
                headers=self.headers
            )
            soup = BeautifulSoup(response.text, 'lxml')
            items = self._extract_products_from_page(soup, CITRUS_XP_PEN_DICT)
            item_list.extend(items)
        
        unique_items = {item['name']: item for item in item_list}.values()
        return list(unique_items)
