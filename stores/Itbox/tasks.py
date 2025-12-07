import logging

from scraper.celery_config import app
from stores.Itbox.itbox_info import WACOM_PAGE_URLS, XP_PEN_PAGE_URLS, XP_PEN_ACTICLES
from stores.Itbox.itbox_model import ItboxStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_itbox_wacom():
    try:
        itbox = ItboxStore(WACOM_PAGE_URLS)
        items = itbox.generate_info()
        if not items:
            itbox.send_allert_notification()
        log_scraper_result(partner_name="ITBOX", brand="WACOM", items_count=len(items), success=bool(items))
        itbox.save_parsed_data(partner_name="ITBOX", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних ITBOX/WACOM: %s", str(e))


@app.task()
def start_itbox_xp_pen():
    try:
        itbox = ItboxStore(XP_PEN_PAGE_URLS)
        items = itbox.generate_info()
        if not items:
            itbox.send_allert_notification()
        log_scraper_result(partner_name="ITBOX", brand="XP-Pen", items_count=len(items), success=bool(items))
        itbox.save_parsed_data(partner_name="ITBOX", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних ITBOX/XP-Pen: %s", str(e))



