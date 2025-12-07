import logging

from scraper.celery_config import app
from stores.Portativ.portativ_info import PORTATIV_ARTICLES
from stores.Portativ.portativ_model import PortativStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_portativ_wacom():
    try:
        portativ = PortativStore(url='https://portativ.ua/ua/catalogsearch/result/?q=wacom')
        items = portativ.generate_info()
        if not items:
            portativ.send_allert_notification()
        log_scraper_result(partner_name="Portativ", brand="WACOM", items_count=len(items), success=bool(items))
        portativ.save_parsed_data(partner_name="Portativ", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Portativ/WACOM: %s", str(e))


@app.task()
def start_portativ_xp_pen():
    try:
        portativ = PortativStore(url='https://portativ.ua/ua/catalogsearch/result/?q=xp-pen')
        items = portativ.generate_info()
        if not items:
            portativ.send_allert_notification()
        log_scraper_result(partner_name="Portativ", brand="XP-Pen", items_count=len(items), success=bool(items))
        portativ.save_parsed_data(partner_name="Portativ", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Portativ/XP-Pen: %s", str(e))



