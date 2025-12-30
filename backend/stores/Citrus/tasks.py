import logging

from app.tasks.worker import celery_app as app
from stores.Citrus.citrus_model import CitrusStore
from stores.Citrus.locators import CitrusLocator


logger = logging.getLogger('scraper')


@app.task()
def start_citrus_wacom():
    try:
        citrus = CitrusStore(url=CitrusLocator.WACOM_PAGE_URL)
        items = citrus.generate_info()
        if not items:
            citrus.send_alert_notification()
        logger.info(f"Scraping completed")
        citrus.save_parsed_data(partner_name="Citrus", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Citrus/WACOM: %s", str(e))


@app.task()
def start_citrus_xp_pen():
    try:
        citrus = CitrusStore(url=CitrusLocator.XP_PEN_PAGE_URL)
        items = citrus.generate_info_xp_pen()
        if not items:
            citrus.send_alert_notification()
        logger.info(f"Scraping completed")
        citrus.save_parsed_data(partner_name="Citrus", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Citrus/XP-Pen: %s", str(e))

