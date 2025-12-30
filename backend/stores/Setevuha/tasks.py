import logging

from app.tasks.worker import celery_app as app
from stores.Setevuha.setevuha_model import SetevuhaStore


logger = logging.getLogger('scraper')


@app.task()
def start_setevuha():
    try:
        setevuha = SetevuhaStore()
        items = setevuha.generate_info()
        if not items:
            setevuha.send_alert_notification()
        logger.info(f"Scraping completed")
        setevuha.save_parsed_data(partner_name="Setevuha", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Setevuha/WACOM: %s", str(e))

