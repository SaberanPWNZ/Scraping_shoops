import logging

from scraper.celery_config import app
from stores.WO.Wo_model import WoStore
from stores.WO.wo_info import wacom_page_urls, WO_WACOM_ARTICLES, xp_pen_page_urls, WO_XP_PEN_ARTICLES
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_wo_wacom():
    try:
        wo = WoStore(wacom_page_urls)
        items = wo.generate_info(articles_dict=WO_WACOM_ARTICLES)
        if not items:
            wo.send_allert_notification()
        log_scraper_result(partner_name="WO", brand="WACOM", items_count=len(items), success=bool(items))
        wo.save_parsed_data(partner_name="WO", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних WO/WACOM: %s", str(e))


@app.task()
def start_wo_xp_pen():
    try:
        wo = WoStore(xp_pen_page_urls)
        items = wo.generate_info(articles_dict=WO_XP_PEN_ARTICLES)
        if not items:
            wo.send_allert_notification()
        log_scraper_result(partner_name="WO", brand="XP-Pen", items_count=len(items), success=bool(items))
        wo.save_parsed_data(partner_name="WO", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних WO/XP-Pen: %s", str(e))
