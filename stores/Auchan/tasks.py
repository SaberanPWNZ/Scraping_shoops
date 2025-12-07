import logging

from scraper.celery_config import app
from stores.Auchan.auchan_model import AuchanStore
from stores.Auchan.locators import AuchanLocator
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_auchan_wacom():
    try:
        auchan = AuchanStore(url=AuchanLocator.WACOM_PAGE_URL, shop_url=AuchanLocator.WACOM_PAGE_URL)
        items = auchan.generate_info()
        if not items:
            auchan.send_allert_notification()
        log_scraper_result(partner_name="Auchan", brand="WACOM", items_count=len(items), success=bool(items))
        auchan.save_parsed_data(partner_name="Auchan", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Auchan/WACOM: %s", str(e))
