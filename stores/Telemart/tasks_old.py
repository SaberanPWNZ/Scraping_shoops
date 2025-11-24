import logging
import os
import django

os.environ["DJANGO_SETTINGS_MODULE"] = "scraper.settings"
django.setup()

from scraper.celery_config import app
from stores.Telemart.telemart_info import TelemartLocators, TELEMART_ARTICLES_XP_PEN, TELEMART_ARTICLES_WACOM
from stores.Telemart.telemart_model import Telemart
from utillities import custom_article_extractor

logger = logging.getLogger('scraping')

import logging
import os
import django

os.environ["DJANGO_SETTINGS_MODULE"] = "scraper.settings"
django.setup()

from scraper.celery_config import app
from stores.Telemart.telemart_info import TelemartLocators, TELEMART_ARTICLES_XP_PEN, TELEMART_ARTICLES_WACOM
from stores.Telemart.telemart_model import Telemart
from utillities import custom_article_extractor

logger = logging.getLogger('scraping')


@app.task()
def start_telemart_wacom():
    """Задача парсинга товаров WACOM от Telemart"""
    try:
        telemart = Telemart(url=TelemartLocators.WACOM_URL)
        telemart.load_items(
            container_locator=TelemartLocators.CONTAINER_LOCATOR,
            pages=2,
            item_locator=TelemartLocators.ITEM_BOX_LOCATOR,
            tag=TelemartLocators.CONTAINER_LOCATOR_TAG
        )
        items = telemart._generate_info_with_articles(
            title_locator=TelemartLocators.ITEM_TITLE,
            price_extractor=lambda elem: telemart.extract_price(
                elem,
                tag=TelemartLocators.CONTAINER_LOCATOR_TAG,
                locator=TelemartLocators.ITEM_PRICE
            ),
            price_locator=TelemartLocators.ITEM_PRICE,
            status_locator=TelemartLocators.ITEM_STATUS,
            article_extractor=lambda name: custom_article_extractor(name, TELEMART_ARTICLES_WACOM)
        )
        
        if not items:
            logger.warning("Не удалось получить данные Telemart/WACOM")
            telemart.send_allert_notification()
        else:
            telemart.save_parsed_data(partner_name="Telemart", items=items, brand='WACOM')
            logger.info("Сохранено/обновлено %d товаров Telemart (бренд WACOM)", len(items))
        
        return items
    except Exception as e:
        logger.error("Ошибка парсинга Telemart/WACOM: %s", str(e))
        return []


@app.task()
def start_telemart_xp_pen():
    """Задача парсинга товаров XP-Pen от Telemart"""
    try:
        telemart = Telemart(url=TelemartLocators.XP_PEN_URL)
        telemart.load_items(
            container_locator=TelemartLocators.CONTAINER_LOCATOR,
            pages=2,
            item_locator=TelemartLocators.ITEM_BOX_LOCATOR,
            tag=TelemartLocators.CONTAINER_LOCATOR_TAG
        )
        items = telemart._generate_info_with_articles(
            title_locator=TelemartLocators.ITEM_TITLE,
            price_extractor=lambda elem: telemart.extract_price(
                elem,
                tag=TelemartLocators.CONTAINER_LOCATOR_TAG,
                locator=TelemartLocators.ITEM_PRICE
            ),
            price_locator=TelemartLocators.ITEM_PRICE,
            status_locator=TelemartLocators.ITEM_STATUS,
            article_extractor=lambda name: custom_article_extractor(name, TELEMART_ARTICLES_XP_PEN)
        )
        
        if not items:
            logger.warning("Не удалось получить данные Telemart/XP-Pen")
            telemart.send_allert_notification()
        else:
            telemart.save_parsed_data(partner_name="Telemart", items=items, brand='XP-Pen')
            logger.info("Сохранено/обновлено %d товаров Telemart (бренд XP-Pen)", len(items))
        
        return items
    except Exception as e:
        logger.error("Ошибка парсинга Telemart/XP-Pen: %s", str(e))
        return []