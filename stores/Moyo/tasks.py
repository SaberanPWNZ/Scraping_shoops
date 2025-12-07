import logging

from scraper.celery_config import app
from stores.Moyo.moyo_model import MoyoStore
from Classes.scraper_utils import log_scraper_result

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
            moyo.send_allert_notification()
        log_scraper_result(partner_name="MOYO", brand="WACOM", items_count=len(items), success=bool(items))
        moyo.save_parsed_data(partner_name="MOYO", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних MOYO/WACOM: %s", str(e))

