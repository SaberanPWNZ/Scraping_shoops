import logging

from app.tasks.worker import celery_app as app
from stores.auchan.auchan_model import AuchanStore
from stores.auchan.locators import AuchanLocator


logger = logging.getLogger('scraper')


@app.task()
def start_auchan_wacom():
    try:
        auchan = AuchanStore(url=AuchanLocator.WACOM_PAGE_URL, shop_url=AuchanLocator.WACOM_PAGE_URL)
        items = auchan.generate_info()
        if not items:
            auchan.send_alert_notification()
        logger.info(f"Scraping completed")
        auchan.save_parsed_data(partner_name="Auchan", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Auchan/WACOM: %s", str(e))
