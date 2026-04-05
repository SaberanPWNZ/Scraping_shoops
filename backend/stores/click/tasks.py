import logging

from app.tasks.worker import celery_app as app
from stores.click.click_info import wacom_page_url, xp_pen_page_url, CLICK_ARTICLES, WACOM_ARTICLES
from stores.click.click_model import ClickStore


logger = logging.getLogger('scraper')


@app.task()
def start_click_wacom():
    try:
        click = ClickStore(wacom_page_url)
        items = click.generate_info(article_dict=WACOM_ARTICLES)
        if not items:
            click.send_alert_notification()
        logger.info(f"Scraping completed")
        click.save_parsed_data(partner_name="Click", items=items, brand="WACOM")
    except Exception as e:
        logger.error("Помилка парсингу данних Click/WACOM: %s", str(e))


@app.task()
def start_click_xp_pen():
    try:
        click = ClickStore(xp_pen_page_url)
        items = click.generate_info(article_dict=CLICK_ARTICLES)
        if not items:
            click.send_alert_notification()
        logger.info(f"Scraping completed")
        click.save_parsed_data(partner_name="Click", items=items, brand="XP-Pen")
    except Exception as e:
        logger.error("Помилка парсингу данних Click/XP-Pen: %s", str(e))
