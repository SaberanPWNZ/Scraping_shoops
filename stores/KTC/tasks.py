import logging

from scraper.celery_config import app
from stores.KTC.ktc_info import KTC_ARTICLES
from stores.KTC.ktc_model import KtcStore
from stores.KTC.locators import KtcLocator
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_ktc_wacom():
    try:
        ktc = KtcStore(url=KtcLocator.WACOM_PAGE_URL)
        ktc.load_items(
            container_locator=KtcLocator.CATALOG_GOODS,
            item_locator=KtcLocator.ITEM_LOOP,
            pages=2,
        )
        items = ktc.generate_info_xp_pen(partner_dict=KTC_ARTICLES)
        if not items:
            ktc.send_allert_notification()
            return

        log_scraper_result(partner_name="KTC", brand="WACOM", items_count=len(items), success=bool(items))
        ktc.save_parsed_data(partner_name="KTC", items=items, brand="WACOM")

    except Exception as e:
        logger.error("Помилка парсингу данних KTC/WACOM: %s", str(e))


@app.task()
def start_ktc_xp_pen():
    try:
        ktc = KtcStore(url=KtcLocator.XP_PEN_PAGE_URL)
        ktc.load_items(
            container_locator=KtcLocator.CATALOG_GOODS,
            item_locator=KtcLocator.ITEM_LOOP,
            pages=2,
        )
        items = ktc.generate_info_xp_pen(partner_dict=KTC_ARTICLES)
        if not items:
            ktc.send_allert_notification()
            return

        log_scraper_result(partner_name="KTC", brand="XP-Pen", items_count=len(items), success=bool(items))
        ktc.save_parsed_data(partner_name="KTC", items=items, brand="XP-Pen")

    except Exception as e:
        logger.error("Помилка парсингу данних KTC/XP-Pen: %s", str(e))
