import os
import django
import logging
from stores.EXE.exe_model import ExeStore
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "scraper.settings")
django.setup()

from scraper.celery_config import app
from stores.EXE.exe_info import WACOM_PAGE_URLS, XP_PEN_PAGES_URL


logger = logging.getLogger(__name__)


@app.task()
def start_exe_wacom():
    """Задача парсинга товаров WACOM от EXE"""
    try:
        exe = ExeStore(urls=WACOM_PAGE_URLS)
        items = exe.scrape_items()
        if not items:
            exe.send_allert_notification()
            logger.warning("Не удалось получить данные EXE/WACOM")
        else:
            exe.save_parsed_data(partner_name="EXE", items=items, brand="WACOM")
            logger.info(f"Сохранено {len(items)} товаров EXE/WACOM")
        return items
    except Exception as e:
        logger.error(f"Ошибка парсинга EXE/WACOM: {e}")
        return []


@app.task()
def start_exe_xp_pen():
    """Задача парсинга товаров XP-Pen от EXE"""
    try:
        exe = ExeStore(urls=XP_PEN_PAGES_URL)
        items = exe.generate_info_wacom()
        if not items:
            exe.send_allert_notification()
            logger.warning("Не удалось получить данные EXE/XP-Pen")
        else:
            exe.save_parsed_data(partner_name="EXE", items=items, brand="XP-Pen")
            logger.info(f"Сохранено {len(items)} товаров EXE/XP-Pen")
        return items
    except Exception as e:
        logger.error(f"Ошибка парсинга EXE/XP-Pen: {e}")
        return []
