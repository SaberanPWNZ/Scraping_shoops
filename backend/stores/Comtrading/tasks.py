import logging

from app.tasks.worker import celery_app as app
from stores.Comtrading.comtrading_info import COMTRADING_ARTICLES_WACOM, COMTRADING_ARTICLES_XP_PEN
from stores.Comtrading.comtrading_model import ComtradingStore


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
            comtrading.send_alert_notification()
        logger.info(f"Scraping completed")
        comtrading.save_parsed_data(partner_name="Comtrading", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Comtrading/WACOM: %s", str(e))


@app.task()
def start_comtrading_xp_pen():
    try:
        comtrading = ComtradingStore(url, payload_xp_pen)
        items = comtrading.generate_info(articles_dict=COMTRADING_ARTICLES_XP_PEN)
        if not items:
            comtrading.send_alert_notification()
        logger.info(f"Scraping completed")
        comtrading.save_parsed_data(partner_name="Comtrading", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Comtrading/XP-Pen: %s", str(e))

