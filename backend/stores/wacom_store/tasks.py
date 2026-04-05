import logging

from app.tasks.worker import celery_app as app
from stores.wacom_store.wacom_store_info import WacomStoreLocator
from stores.wacom_store.wacomstore_model import WacomStore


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
            wacom.send_alert_notification()
        logger.info(f"Scraping completed")
        wacom.save_parsed_data(partner_name='WacomStore', items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних WacomStore/WACOM: %s", str(e))

