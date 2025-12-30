import logging

from app.tasks.worker import celery_app as app
from stores.CAN.can_info import wacom_pages_urls, CAN_WACOM_ARICLES, xp_pen_pages_urls, CAN_XP_PEN_ARRICLES
from stores.CAN.can_model import CanStore


logger = logging.getLogger('scraper')


@app.task()
def start_can_wacom():
    try:
        can = CanStore(wacom_pages_urls)
        items = can.generate_info_with_using_articles_dict(CAN_WACOM_ARICLES)
        if not items:
            can.send_alert_notification()
        logger.info(f"Scraping completed")
        can.save_parsed_data(partner_name="CAN", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних CAN/WACOM: %s", str(e))


@app.task()
def start_can_xp_pen():
    try:
        can = CanStore(xp_pen_pages_urls)
        items = can.generate_info_with_using_articles_dict(CAN_XP_PEN_ARRICLES)
        if not items:
            can.send_alert_notification()
        logger.info(f"Scraping completed")
        can.save_parsed_data(partner_name="CAN", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних CAN/XP-Pen: %s", str(e))

