import logging

from scraper.celery_config import app
from stores.Brain.brain_info import BRAIN_ARTICLES_WACOM, XP_PEN_PAGES, WACOM_PAGES, BRAIN_ARTICLES_XP_PEN
from stores.Brain.brain_model import BrainStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_brain_wacom():
    try:
        brain = BrainStore(urls=WACOM_PAGES)
        items = brain.generate_info_wacom(BRAIN_ARTICLES_WACOM)
        if not items:
            brain.send_allert_notification()
        log_scraper_result(partner_name="Brain", brand="WACOM", items_count=len(items), success=bool(items))
        brain.save_parsed_data(partner_name="Brain", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Brain/WACOM: %s", str(e))


@app.task()
def start_brain_xp_pen():
    try:
        brain = BrainStore(urls=XP_PEN_PAGES)
        items = brain.generate_info_wacom(BRAIN_ARTICLES_XP_PEN)
        if not items:
            brain.send_allert_notification()
        log_scraper_result(partner_name="Brain", brand="XP-Pen", items_count=len(items), success=bool(items))
        brain.save_parsed_data(partner_name="Brain", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Brain/XP-Pen: %s", str(e))



