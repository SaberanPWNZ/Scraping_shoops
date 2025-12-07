import logging

from scraper.celery_config import app
from stores.Foxtrot.foxtrot_info import WACOM_URL, XP_PEN_URL, FOXTROT_ARTICLES_WACOM, FOXTROT_ARTICLES
from stores.Foxtrot.shop_model import FoxtrotStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_foxtrot_wacom():
    try:
        foxtrot = FoxtrotStore(url=WACOM_URL)
        items = foxtrot.generate_info(articles_dict=FOXTROT_ARTICLES_WACOM)
        if not items:
            foxtrot.send_allert_notification()
        log_scraper_result(partner_name="Foxtrot", brand="WACOM", items_count=len(items), success=bool(items))
        foxtrot.save_parsed_data(partner_name="Foxtrot", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Foxtrot/WACOM: %s", str(e))


@app.task()
def start_foxtrot_xp_pen():
    try:
        foxtrot = FoxtrotStore(url=XP_PEN_URL)
        items = foxtrot.generate_info(articles_dict=FOXTROT_ARTICLES)
        if not items:
            foxtrot.send_allert_notification()
        log_scraper_result(partner_name="Foxtrot", brand="XP-Pen", items_count=len(items), success=bool(items))
        foxtrot.save_parsed_data(partner_name="Foxtrot", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Foxtrot/XP-Pen: %s", str(e))


