import logging

from scraper.celery_config import app
from stores.Click.click_info import wacom_page_url, xp_pen_page_url, CLICK_ARTICLES, WACOM_ARTICLES
from stores.Click.click_model import ClickStore
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task()
def start_click_wacom():
    try:
        click = ClickStore(wacom_page_url)
        items = click.generate_info(article_dict=WACOM_ARTICLES)
        if not items:
            click.send_allert_notification()
        log_scraper_result(partner_name="Click", brand="WACOM", items_count=len(items), success=bool(items))
        click.save_parsed_data(partner_name="Click", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Click/WACOM: %s", str(e))


@app.task()
def start_click_xp_pen():
    try:
        click = ClickStore(xp_pen_page_url)
        items = click.generate_info(article_dict=CLICK_ARTICLES)
        if not items:
            click.send_allert_notification()
        log_scraper_result(partner_name="Click", brand="XP-Pen", items_count=len(items), success=bool(items))
        click.save_parsed_data(partner_name="Click", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Click/XP-Pen: %s", str(e))
