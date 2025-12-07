import logging

from scraper.celery_config import app
from stores.F.fotos_config import F_ARTICLES_WACOM, F_ARTICLES_XP_PEN
from stores.F.fotos_model import FStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_fotos():
    try:
        f = FStore(shop_url='https://f.ua/ua/shop/graficheskie-planshety/wacom/?sticker=fua')
        items = f.generate_info('https://f.ua/ua/shop/graficheskie-planshety/wacom/?sticker=fua', F_ARTICLES_WACOM)
        if not items:
            f.send_allert_notification()
        log_scraper_result(partner_name='Fotos', brand='WACOM', items_count=len(items), success=bool(items))
        f.save_parsed_data(partner_name='Fotos', items=items, brand='WACOM')
    except Exception as e:
        logger.error("Помилка парсингу данних Fotos/WACOM: %s", str(e))


@app.task()
def start_fotos_xp_pen():
    try:
        f = FStore(shop_url='https://f.ua/ua/shop/graficheskie-planshety/xp-pen/?sticker=fua')
        items = f.generate_info('https://f.ua/ua/shop/graficheskie-planshety/xp-pen/?sticker=fua', F_ARTICLES_XP_PEN)
        if not items:
            f.send_allert_notification()
        log_scraper_result(partner_name='Fotos', brand='XP-Pen', items_count=len(items), success=bool(items))
        f.save_parsed_data(partner_name='Fotos', items=items, brand='XP-Pen')
    except Exception as e:
        logger.error("Помилка парсингу данних Fotos/XP-Pen: %s", str(e))
