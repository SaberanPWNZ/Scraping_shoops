import logging

from scraper.celery_config import app
from stores.Setevuha.setevuha_model import SetevuhaStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_setevuha():
    try:
        setevuha = SetevuhaStore()
        items = setevuha.generate_info()
        if not items:
            setevuha.send_allert_notification()
        log_scraper_result(partner_name="Setevuha", brand="WACOM", items_count=len(items), success=bool(items))
        setevuha.save_parsed_data(partner_name="Setevuha", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Setevuha/WACOM: %s", str(e))

