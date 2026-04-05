import logging

from app.tasks.worker import celery_app as app
from stores.itbox.itbox_info import WACOM_PAGE_URLS, XP_PEN_PAGE_URLS, XP_PEN_ACTICLES
from stores.itbox.itbox_model import ItboxStore


logger = logging.getLogger('scraper')


@app.task()
def start_itbox_wacom():
    try:
        itbox = ItboxStore(WACOM_PAGE_URLS)
        items = itbox.generate_info()
        if not items:
            itbox.send_alert_notification()
        logger.info(f"Scraping completed")
        itbox.save_parsed_data(partner_name="ITBOX", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних ITBOX/WACOM: %s", str(e))


@app.task()
def start_itbox_xp_pen():
    try:
        itbox = ItboxStore(XP_PEN_PAGE_URLS)
        items = itbox.generate_info()
        if not items:
            itbox.send_alert_notification()
        logger.info(f"Scraping completed")
        itbox.save_parsed_data(partner_name="ITBOX", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних ITBOX/XP-Pen: %s", str(e))



