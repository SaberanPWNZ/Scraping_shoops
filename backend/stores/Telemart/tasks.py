import logging
from typing import Dict, Any, Optional
from app.tasks.worker import celery_app as app
from playwright.sync_api import sync_playwright


logger = logging.getLogger('scraper')


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def scrape_telemart_products(self, articles: list) -> Dict[str, Any]:
    try:
        logger.info("Starting Telemart scraping task for %d articles", len(articles))

        scraped_data = []
        errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()

            try:
                for article in articles:
                    try:
                        product_data = _scrape_single_product(page, article)
                        if product_data:
                            scraped_data.append(product_data)
                            logger.info("Successfully scraped product: %s", article)
                        else:
                            errors.append(f"No data found for article: {article}")
                    except Exception as e:
                        error_msg = f"Error scraping article {article}: {str(e)}"
                        logger.error(error_msg)
                        errors.append(error_msg)
            finally:
                browser.close()

        result = {
            "scraped_count": len(scraped_data),
            "error_count": len(errors),
            "data": scraped_data,
            "errors": errors,
            "store": "telemart",
        }

        logger.info(
            "Telemart scraping completed. Scraped: %d, Errors: %d",
            len(scraped_data),
            len(errors),
        )

        return result

    except Exception as exc:
        logger.error("Telemart scraping task failed: %s", str(exc))
        if self.request.retries < self.max_retries:
            logger.info(
                "Retrying Telemart scraping task in %d seconds",
                self.default_retry_delay,
            )
            raise self.retry(exc=exc, countdown=self.default_retry_delay)
        raise exc


def _scrape_single_product(page, article: str) -> Optional[Dict[str, Any]]:
    try:
        search_url = f"https://telemart.ua/ua/search/?q={article}"
        page.goto(search_url, timeout=30000)

        try:
            page.wait_for_selector(".product-item .product-item__title a", timeout=10000)
            product_link = page.query_selector(".product-item .product-item__title a")
            if not product_link:
                return None
                
            product_url = product_link.get_attribute("href")
            page.goto(product_url, timeout=30000)

            product_name = page.query_selector(".product-title")
            product_name = product_name.inner_text().strip() if product_name else None

            price_elem = page.query_selector(".product-price .price")
            product_price = None
            if price_elem:
                price_text = price_elem.inner_text().strip()
                price_clean = "".join(filter(lambda x: x.isdigit() or x == ".", price_text))
                product_price = float(price_clean) if price_clean else None

            availability_elem = page.query_selector(".product-availability, .availability")
            product_availability = availability_elem.inner_text().strip() if availability_elem else "Unknown"

            if product_name and product_price:
                return {
                    "article": article,
                    "name": product_name,
                    "price": product_price,
                    "availability": product_availability,
                    "url": product_url,
                    "store": "telemart",
                }

        except Exception:
            logger.warning("Product not found for article: %s", article)
            return None

    except Exception as e:
        logger.error("Error scraping product %s: %s", article, str(e))
        return None


@app.task
def update_telemart_prices(articles: list) -> Dict[str, Any]:
    logger.info("Starting Telemart price update for %d articles", len(articles))

    try:
        result = scrape_telemart_products.delay(articles)
        return {
            "task_id": result.id,
            "status": "initiated",
            "articles_count": len(articles),
        }
    except Exception as e:
        logger.error("Failed to initiate Telemart price update: %s", str(e))
        return {"status": "failed", "error": str(e)}
