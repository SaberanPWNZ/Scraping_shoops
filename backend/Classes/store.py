import logging
import re
from typing import List, Dict, Optional
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from Classes.status import Status
from app.core.config import settings
from app.domain.models.partner import Partner, PartnerItem, PriceHistory, ArticleMapping
from app.domain.models.item import Item, ItemPrice, ItemPartnerLink

logger = logging.getLogger(__name__)


def get_sync_db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    engine = create_engine(settings.SYNC_DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


class BaseStore:
    def __init__(self, shop_url, headers=None, cookies=None):
        self.soup = Scraper()
        self.url = shop_url
        self.headers = headers or {
            'User-Agent': settings.SCRAPING_USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        }
        self.cookies = cookies
        self.all_items = None
        self.items = []
        self.pagination_param = "?page="
        self._article_mappings_cache: Optional[Dict[str, str]] = None

    def get_article_mappings(self, partner_name: str, brand: str) -> Dict[str, str]:
        if self._article_mappings_cache is not None:
            return self._article_mappings_cache
        
        try:
            db = get_sync_db()
            partner = db.execute(
                select(Partner).where(Partner.name == partner_name)
            ).scalar_one_or_none()
            
            if not partner:
                db.close()
                return {}
            
            mappings = db.execute(
                select(ArticleMapping).where(
                    ArticleMapping.partner_id == partner.id,
                    ArticleMapping.is_active == True
                )
            ).scalars().all()
            
            self._article_mappings_cache = {
                m.partner_article.upper(): m.internal_article.upper()
                for m in mappings
            }
            db.close()
            return self._article_mappings_cache
        except Exception as e:
            logger.error(f"Error fetching article mappings: {e}")
            return {}

    def get_soup(self, link):
        response = requests.get(link, headers=self.headers, timeout=settings.SCRAPING_TIMEOUT)
        response.raise_for_status()
        return BeautifulSoup(response.text, 'lxml')

    def send_alert_notification(self):
        from app.infrastructure.external.telegram import TelegramNotifier
        notifier = TelegramNotifier()
        notifier.send_message(f'Не вдалось завантажити данні - {self.__class__.__name__}')

    def load_items(self, container_locator=None, item_locator=None, pages=None, tag=None):
        self.all_items = []
        if isinstance(pages, int):
            urls = [f"{self.url}{self.pagination_param}{i}" for i in range(1, pages + 1)]
        elif isinstance(pages, list):
            urls = pages
        else:
            raise ValueError("`pages` must be int (pages count) or list.")

        for url in urls:
            try:
                response = requests.get(url, headers=self.headers, timeout=settings.SCRAPING_TIMEOUT)
                if response.status_code != 200:
                    logger.warning(f"Error with {url}: {response.status_code}")
                    continue

                soup = BeautifulSoup(response.text, "html.parser")
                self.all_items.extend(self.extract_items_by_locator(soup, container_locator, item_locator, tag))
            except Exception as e:
                logger.error(f"Error loading items from {url}: {e}")

        return self.all_items

    def extract_items_by_locator(self, soup, container_locator, item_locator, tag=None):
        container = soup.find(tag, class_=container_locator)
        if container:
            return container.find_all(class_=item_locator)
        return []

    def generate_info(self, title_locator, price_locator=None, status_locator=None):
        if self.all_items is None:
            raise ValueError("Data not loaded. Call `load_items` first.")

        item_list = []
        for elem in self.all_items:
            name_elem = elem.find(class_=title_locator)
            if not name_elem:
                continue
                
            name = name_elem.get_text(strip=True)
            article = self._extract_article_from_title(name)
            price = None
            status = None
            
            if price_locator:
                price_element = elem.find(class_=price_locator)
                if price_element:
                    price = self._clean_price(price_element.get('data-price', '').strip())

            if status_locator:
                status_element = elem.find(class_=status_locator)
                status = status_element.get_text() if status_element else None

            card_item = {
                'name': name,
                'price': price,
                'article': article,
                'status': status,
            }
            item_list.append(card_item)

        return item_list
      
    def compare_data(self, partner_items_list: List[dict]) -> List[str]:
        db = get_sync_db()
        missing_items = []
        
        try:
            for elem in partner_items_list:
                article = elem.get('article', '').upper()
                if not article:
                    continue

                price_partner = elem.get('price')
                if price_partner is None:
                    continue

                item = db.execute(
                    select(Item).where(Item.article == article)
                ).scalar_one_or_none()

                if item and item.rrp_price:
                    item_price = int(item.rrp_price)
                    price_partner = int(price_partner)
                    
                    if price_partner == item_price:
                        missing_items.append(f'✅ {article} - Ціна партнера: {price_partner} грн, РРЦ: {item_price} грн')
                    elif price_partner < item_price:
                        missing_items.append(f'🛑 {article} - Ціна нижча за РРЦ: {price_partner} грн, РРЦ: {item_price} грн')
                    else:
                        missing_items.append(f'⚠️ {article} - Ціна вища за РРЦ: {price_partner} грн, РРЦ: {item_price} грн')
                else:
                    missing_items.append(f'🔍 {article} не знайдено в базі данних')
        finally:
            db.close()

        return sorted(missing_items, key=lambda x: (not x.startswith('🛑'), x))

    def compare_data_xp_pen(self, partner_items_list, article_dict, price_field='rrp_price') -> List[str]:
        db = get_sync_db()
        missing_items = []
        
        try:
            for elem in partner_items_list:
                name = elem.get('name')
                price_partner = int(elem['price']) if elem.get('price') else None
                article = article_dict.get(name)

                if not article:
                    continue

                item = db.execute(
                    select(Item).where(Item.article == article)
                ).scalar_one_or_none()

                if item:
                    item_price = int(getattr(item, price_field) or 0)
                    if price_partner == item_price:
                        missing_items.append(f'✅ {article} - Ціна партнера: {price_partner} грн, РРЦ: {item_price} грн')
                    elif price_partner < item_price:
                        missing_items.append(f'🛑 {article} - Ціна нижча за РРЦ: {price_partner} грн, РРЦ: {item_price} грн')
                    else:
                        missing_items.append(f'⚠️ {article} - Ціна вища за РРЦ: {price_partner} грн, РРЦ: {item_price} грн')
                else:
                    missing_items.append(f'🔍 {name} не знайдено в базі данних')
        finally:
            db.close()

        return sorted(missing_items, key=lambda x: (not x.startswith('✅'), x))

    def _generate_info_with_articles(self, title_locator=None, price_locator=None, status_locator=None,
                                     article_extractor=None, price_extractor=None, status_extractor=None):
        if self.all_items is None:
            raise ValueError("Data not loaded. Call `load_items` first.")

        item_list = []
        for elem in self.all_items:
            name_element = elem.find(class_=title_locator) if title_locator else None
            name = name_element.get_text(strip=True) if name_element else None

            article = article_extractor(name) if article_extractor and name else None

            price = None
            if price_extractor:
                extracted_price = price_extractor(elem)
                price = self._clean_price(extracted_price) if extracted_price else None
            elif price_locator:
                price_element = elem.select_one(price_locator)
                price = self._clean_price(price_element.get_text(strip=True)) if price_element else None

            status = None
            if status_extractor:
                status = status_extractor(elem)
            elif status_locator:
                status_element = elem.select_one(status_locator)
                status = Status.not_in_stock if status_element else Status.in_stock

            item_list.append({
                'name': name,
                'article': article,
                'price': price,
                'status': status,
            })

        return item_list

    def generate_info_with_many_links(self, links: list, products_link_locator: str, name_elem_locator: str,
                                      price_elem_locator: str, article_elem_locator: str):
        for link in links:
            soup = self.get_soup(link)
            product_items = soup.find_all(class_=products_link_locator)

            for item in product_items:
                try:
                    name_elem = item.find(class_=name_elem_locator)
                    price_elem = item.find(class_=price_elem_locator)
                    article_elem = item.find(class_=article_elem_locator)

                    price = price_elem.text.strip().split('₴')[0].strip().replace(' ', '') if price_elem else "0"
                    article = article_elem.text.strip() if article_elem else None

                    card_item = {
                        "name": name_elem.text.strip() if name_elem else "N/A",
                        "price": price.split(',')[0],
                        "article": article,
                        "status": Status.in_stock
                    }
                    self.items.append(card_item)
                except Exception as ex:
                    logger.error(f"Error processing {link}: {ex}")

        return self.items

    def save_parsed_data(self, partner_name: str, items: List[dict], brand: str):
        db = get_sync_db()
        
        try:
            partner = db.execute(
                select(Partner).where(Partner.name == partner_name)
            ).scalar_one_or_none()
            
            if not partner:
                partner = Partner(
                    name=partner_name,
                    slug=partner_name.lower().replace(' ', '-'),
                    is_active=True
                )
                db.add(partner)
                db.commit()
                db.refresh(partner)

            for item in items:
                article = item.get('article')
                price = item.get('price')
                raw_status = item.get('status')

                if not article or price is None or price == "":
                    continue

                try:
                    price = float(price)
                except (ValueError, TypeError):
                    continue

                catalog_item = db.execute(
                    select(Item).where(Item.article == article)
                ).scalar_one_or_none()
                
                if not catalog_item:
                    logger.warning(f"Item with article {article} not found in catalog, skipping")
                    continue

                availability = self._parse_availability(raw_status)

                partner_item = db.execute(
                    select(PartnerItem).where(
                        PartnerItem.partner_id == partner.id,
                        PartnerItem.article == article
                    )
                ).scalar_one_or_none()

                if not partner_item:
                    partner_item = PartnerItem(
                        partner_id=partner.id,
                        article=article,
                        price=price,
                        availability=str(availability),
                    )
                    db.add(partner_item)
                    db.commit()
                    db.refresh(partner_item)
                else:
                    old_price = partner_item.price
                    if old_price and float(old_price) != price:
                        self._notify_price_change(partner_name, article, old_price, price, availability)
                    
                    partner_item.price = price
                    partner_item.availability = str(availability)
                    db.commit()

                price_history = PriceHistory(
                    partner_item_id=partner_item.id,
                    price=price
                )
                db.add(price_history)

                self._update_item_price(db, catalog_item, partner, price, availability)
                self._update_item_partner_link(db, catalog_item, partner, article, availability, item.get('url', ''))

            db.commit()
        except Exception as e:
            logger.error(f"Error saving parsed data: {e}")
            db.rollback()
        finally:
            db.close()

    def _update_item_price(self, db: Session, catalog_item: Item, partner: Partner, price: float, availability: bool):
        item_price = db.execute(
            select(ItemPrice).where(
                ItemPrice.item_id == catalog_item.id,
                ItemPrice.partner_id == partner.id
            )
        ).scalar_one_or_none()

        if item_price:
            item_price.price = price
            item_price.is_available = availability
        else:
            item_price = ItemPrice(
                item_id=catalog_item.id,
                partner_id=partner.id,
                price=price,
                currency='UAH',
                is_available=availability
            )
            db.add(item_price)

    def _update_item_partner_link(self, db: Session, catalog_item: Item, partner: Partner, 
                                   article: str, availability: bool, url: str = ''):
        link = db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == catalog_item.id,
                ItemPartnerLink.partner_id == partner.id
            )
        ).scalar_one_or_none()

        if link:
            link.partner_article = article
            link.is_active = availability
            if url:
                link.partner_url = url
        else:
            link = ItemPartnerLink(
                item_id=catalog_item.id,
                partner_id=partner.id,
                partner_article=article,
                partner_url=url or '',
                is_active=availability
            )
            db.add(link)

    def _notify_price_change(self, partner_name: str, article: str, old_price: float, new_price: float, availability: bool):
        if not availability:
            return
            
        try:
            from app.infrastructure.external.telegram import TelegramNotifier
            notifier = TelegramNotifier()
            
            if float(new_price) < float(old_price):
                message = f"🛑 {partner_name}: {article}\nЦіна знижена: {old_price} → {new_price} грн"
            else:
                message = f"⚠️ {partner_name}: {article}\nЦіна підвищена: {old_price} → {new_price} грн"
            
            notifier.send_message(message)
        except Exception as e:
            logger.error(f"Error sending notification: {e}")

    def _parse_availability(self, raw_status) -> bool:
        if raw_status is None:
            return False
        if isinstance(raw_status, bool):
            return raw_status
        if isinstance(raw_status, str):
            return raw_status.lower() in ['в наявності', 'доступно', 'есть', 'є', 'in_stock', 'in stock']
        return False

    def _extract_article_from_title(self, title: str) -> Optional[str]:
        patterns = [
            r'\(([A-Z0-9\-]+)\)$',
            r'([A-Z]{2,3}[0-9\-]+[A-Z0-9\-]*)',
        ]
        for pattern in patterns:
            match = re.search(pattern, title)
            if match:
                return match.group(1)
        return None

    def _clean_price(self, price_str: str) -> Optional[str]:
        if not price_str:
            return None
        cleaned = re.sub(r'[^\d]', '', str(price_str))
        return cleaned if cleaned else None

    def extract_price(self, element, locator=None, tag=None, attribute=None):
        if attribute and element.has_attr(attribute):
            return self._clean_price(element[attribute])
        if tag and locator:
            price_element = element.find(tag, class_=locator)
            if price_element:
                return self._clean_price(price_element.get_text(strip=True))
        return None


class Scraper:
    def __init__(self):
        self.response = None
        self.soup = None

    def get(self, url, headers=None, cookies=None):
        self.response = requests.get(url, headers=headers, cookies=cookies, timeout=settings.SCRAPING_TIMEOUT)
        if not self.is_successful():
            raise ValueError(f"Request error: {self.response.status_code}")
        return self.response

    def get_text(self):
        self._check_response()
        self.soup = BeautifulSoup(self.response.text, 'lxml')
        return self.soup

    def find_element(self, **kwargs):
        self._check_soup()
        return self.soup.find(**kwargs)

    def find_all_elements(self, **kwargs):
        self._check_soup()
        return self.soup.find_all(**kwargs)

    def find_next_element(self, **kwargs):
        self._check_soup()
        return self.soup.find_next(**kwargs)

    def _get_status_code(self):
        self._check_response()
        return self.response.status_code

    def is_successful(self):
        return self._get_status_code() == 200

    def _check_response(self):
        if not self.response:
            raise ValueError("No request made. Call `get` first.")

    def _check_soup(self):
        if not self.soup:
            raise ValueError("HTML content not loaded. Call `get_text` first.")
