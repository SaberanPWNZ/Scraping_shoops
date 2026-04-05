import logging

from app.tasks.worker import celery_app as app
from stores.portativ.portativ_info import PORTATIV_ARTICLES
from stores.portativ.portativ_model import PortativStore


logger = logging.getLogger('scraper')


@app.task()
def start_portativ_wacom():
    try:
        portativ = PortativStore(url='https://portativ.ua/ua/catalogsearch/result/?q=wacom')
        items = portativ.generate_info()
        if not items:
            portativ.send_alert_notification()
        logger.info(f"Scraping completed")
        portativ.save_parsed_data(partner_name="Portativ", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Portativ/WACOM: %s", str(e))


@app.task()
def start_portativ_xp_pen():
    try:
        portativ = PortativStore(url='https://portativ.ua/ua/catalogsearch/result/?q=xp-pen')
        items = portativ.generate_info()
        if not items:
            portativ.send_alert_notification()
        logger.info(f"Scraping completed")
        portativ.save_parsed_data(partner_name="Portativ", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Portativ/XP-Pen: %s", str(e))



