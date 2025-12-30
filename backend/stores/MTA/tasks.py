import logging

from app.tasks.worker import celery_app as app
from stores.MTA.mta_config import MTA_ITEMS, MTA_ITEMS_XP_PEN
from stores.MTA.mta_model import MtaStore


logger = logging.getLogger('scraper')


@app.task()
def start_mta_wacom():
    try:
        mta = MtaStore()
        items = mta.scrape_items(url_query_part='wacom', manufactures_part_of_url='wacom',
                                 url_pages_count=3, articles_dict=MTA_ITEMS)
        if not items:
            mta.send_alert_notification()
        logger.info(f"Scraping completed")
        mta.save_parsed_data(partner_name='MTA', items=items, brand='WACOM')
    except Exception as e:
        logger.error("Помилка парсингу данних MTA/WACOM: %s", str(e))


@app.task()
def start_mta_xp_pen():
    try:
        mta = MtaStore()
        items = mta.scrape_items(manufactures_part_of_url='xp-pen', url_query_part='xp-pen',
                                 url_pages_count=4, articles_dict=MTA_ITEMS_XP_PEN)
        if not items:
            mta.send_alert_notification()
        logger.info(f"Scraping completed")
        mta.save_parsed_data(partner_name='MTA', items=items, brand='XP-Pen')
    except Exception as e:
        logger.error("Помилка парсингу данних MTA/XP-Pen: %s", str(e))


