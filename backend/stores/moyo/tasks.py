import logging

from app.tasks.worker import celery_app as app
from stores.moyo.moyo_model import MoyoStore


logger = logging.getLogger('scraper')

urls = [
    'https://www.moyo.ua/ua/acsessor/acsessor_for_comp/manipulators/wacom/?page=1',
    'https://www.moyo.ua/ua/acsessor/acsessor_for_comp/manipulators/wacom/?page=2',
]


@app.task()
def start_moyo():
    try:
        moyo = MoyoStore(urls)
        items = moyo.generate_info_from_moyo()
        if not items:
            moyo.send_alert_notification()
        logger.info(f"Scraping completed")
        moyo.save_parsed_data(partner_name="MOYO", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних MOYO/WACOM: %s", str(e))

