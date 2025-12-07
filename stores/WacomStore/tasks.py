import logging

from scraper.celery_config import app
from stores.WacomStore.wacomsotre_info import WacomStoreLocator
from stores.WacomStore.wacomstore_model import WacomStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_wacom_store_wacom():
    try:
        wacom = WacomStore()
        items = wacom.generate_info_with_many_links(links=WacomStoreLocator.urls,
                                                    products_link_locator=WacomStoreLocator.items_main_block,
                                                    name_elem_locator=WacomStoreLocator.name_elem,
                                                    price_elem_locator=WacomStoreLocator.price_elem,
                                                    article_elem_locator=WacomStoreLocator.article_elem)
        if not items:
            wacom.send_allert_notification()
        log_scraper_result(partner_name='WacomStore', brand='WACOM', items_count=len(items), success=bool(items))
        wacom.save_parsed_data(partner_name='WacomStore', items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних WacomStore/WACOM: %s", str(e))

