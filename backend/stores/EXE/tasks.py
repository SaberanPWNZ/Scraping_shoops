import logging

from stores.EXE.exe_model import ExeStore
from app.tasks.worker import celery_app as app
from stores.EXE.exe_info import WACOM_PAGE_URLS, XP_PEN_PAGES_URL


logger = logging.getLogger('scraper')


@app.task()
def start_exe_wacom():
    """Задача парсинга товаров WACOM от EXE"""
    try:
        exe = ExeStore(urls=WACOM_PAGE_URLS)
        items = exe.scrape_items()
        if not items:
            exe.send_alert_notification()
        logger.info(f"Scraping completed")
        exe.save_parsed_data(partner_name="EXE", items=items, brand="WACOM")
        return items
    except Exception as e:
        logger.error("Ошибка парсинга EXE/WACOM: %s", str(e))
        return []


@app.task()
def start_exe_xp_pen():
    """Задача парсинга товаров XP-Pen от EXE"""
    try:
        exe = ExeStore(urls=XP_PEN_PAGES_URL)
        items = exe.generate_info_wacom()
        if not items:
            exe.send_alert_notification()
        logger.info(f"Scraping completed")
        exe.save_parsed_data(partner_name="EXE", items=items, brand="XP-Pen")
        return items
    except Exception as e:
        logger.error("Ошибка парсинга EXE/XP-Pen: %s", str(e))
        return []
