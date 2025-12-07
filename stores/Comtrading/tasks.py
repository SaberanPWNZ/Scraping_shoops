import logging

from scraper.celery_config import app
from stores.Comtrading.comtrading_info import COMTRADING_ARTICLES_WACOM, COMTRADING_ARTICLES_XP_PEN
from stores.Comtrading.comtrading_model import ComtradingStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')

url = 'https://api2.comtrading.ua/search?lang=ua'

payload_wacom = {"query": "wacom", 'size': 100}
payload_xp_pen = {"query": "xp-pen", 'size': 100}


@app.task()
def start_comtrading_wacom():
    try:
        comtrading = ComtradingStore(url, payload_wacom)
        items = comtrading.generate_info(articles_dict=COMTRADING_ARTICLES_WACOM)
        if not items:
            comtrading.send_allert_notification()
        log_scraper_result(partner_name="Comtrading", brand="WACOM", items_count=len(items), success=bool(items))
        comtrading.save_parsed_data(partner_name="Comtrading", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Comtrading/WACOM: %s", str(e))


@app.task()
def start_comtrading_xp_pen():
    try:
        comtrading = ComtradingStore(url, payload_xp_pen)
        items = comtrading.generate_info(articles_dict=COMTRADING_ARTICLES_XP_PEN)
        if not items:
            comtrading.send_allert_notification()
        log_scraper_result(partner_name="Comtrading", brand="XP-Pen", items_count=len(items), success=bool(items))
        comtrading.save_parsed_data(partner_name="Comtrading", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Comtrading/XP-Pen: %s", str(e))

