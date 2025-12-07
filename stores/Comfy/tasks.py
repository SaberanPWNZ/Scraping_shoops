import logging

from scraper.celery_config import app
from stores.Comfy.comfy_info import ComfyLocators, wacom_comfy_payload, xp_pen_comfy_payload
from stores.Comfy.comfy_model import ComfyStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_comfy_wacom():
    try:
        comfy = ComfyStore()
        items = comfy.generate_info(payload=wacom_comfy_payload, articles_dict=ComfyLocators.COMFY_WACOM_ARICLES)
        if not items:
            comfy.send_allert_notification()
        log_scraper_result(partner_name="Comfy", brand="WACOM", items_count=len(items), success=bool(items))
        comfy.save_parsed_data(partner_name="Comfy", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Comfy/WACOM: %s", str(e))


@app.task()
def start_comfy_xp_pen():
    try:
        comfy = ComfyStore()
        items = comfy.generate_info(payload=xp_pen_comfy_payload, articles_dict=ComfyLocators.COMFY_XP_PEN_ARTICLES)
        if not items:
            comfy.send_allert_notification()
        log_scraper_result(partner_name="Comfy", brand="XP-Pen", items_count=len(items), success=bool(items))
        comfy.save_parsed_data(partner_name="Comfy", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Comfy/XP-Pen: %s", str(e))
