import logging

from stores.EXE.exe_model import ExeStore
from scraper.celery_config import app
from stores.EXE.exe_info import WACOM_PAGE_URLS, XP_PEN_PAGES_URL
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_exe_wacom():
    """Задача парсинга товаров WACOM от EXE"""
    try:
        exe = ExeStore(urls=WACOM_PAGE_URLS)
        items = exe.scrape_items()
        if not items:
            exe.send_allert_notification()
        log_scraper_result(partner_name="EXE", brand="WACOM", items_count=len(items), success=bool(items))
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
            exe.send_allert_notification()
        log_scraper_result(partner_name="EXE", brand="XP-Pen", items_count=len(items), success=bool(items))
        exe.save_parsed_data(partner_name="EXE", items=items, brand="XP-Pen")
        return items
    except Exception as e:
        logger.error("Ошибка парсинга EXE/XP-Pen: %s", str(e))
        return []
