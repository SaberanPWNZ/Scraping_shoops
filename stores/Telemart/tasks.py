"""
Celery tasks for Telemart store scraping.

This module contains asynchronous tasks for scraping product data from Telemart store.
"""

import logging
from typing import Dict, Any, Optional
from celery import current_app as app
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from Classes.scraper_utils import log_scraper_result

logger = logging.getLogger('scraper')


@app.task(bind=True, max_retries=3, default_retry_delay=60)
def scrape_telemart_products(self, articles: list) -> Dict[str, Any]:
    """
    Scrape product information from Telemart store.

    Args:
        articles (list): List of product articles to scrape

    Returns:
        Dict[str, Any]: Dictionary containing scraped product data and metadata

    Raises:
        Exception: Re-raises exceptions after max retries
    """
    try:
        logger.info("Starting Telemart scraping task for %d articles", len(articles))

        # Configure Chrome options
        chrome_options = Options()
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")

        driver = None
        scraped_data = []
        errors = []

        try:
            driver = webdriver.Chrome(options=chrome_options)
            driver.set_page_load_timeout(30)

            for article in articles:
                try:
                    product_data = _scrape_single_product(driver, article)
                    if product_data:
                        scraped_data.append(product_data)
                        logger.info("Successfully scraped product: %s", article)
                    else:
                        errors.append(f"No data found for article: {article}")

                except Exception as e:
                    error_msg = f"Error scraping article {article}: {str(e)}"
                    logger.error(error_msg)
                    errors.append(error_msg)

        except WebDriverException as e:
            error_msg = f"WebDriver error: {str(e)}"
            logger.error(error_msg)
            raise Exception(error_msg)

        finally:
            if driver:
                driver.quit()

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


def _scrape_single_product(
    driver: webdriver.Chrome, article: str
) -> Optional[Dict[str, Any]]:
    """
    Scrape a single product from Telemart.

    Args:
        driver (webdriver.Chrome): Chrome webdriver instance
        article (str): Product article to scrape

    Returns:
        Optional[Dict[str, Any]]: Product data if found, None otherwise
    """
    try:
        # Build search URL for Telemart
        search_url = f"https://telemart.ua/ua/search/?q={article}"
        driver.get(search_url)

        # Wait for search results to load
        wait = WebDriverWait(driver, 10)

        # Try to find product in search results
        try:
            product_link = wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, ".product-item .product-item__title a")
                )
            )
            product_url = product_link.get_attribute("href")

            # Navigate to product page
            driver.get(product_url)

            # Extract product information
            product_name = _get_element_text(driver, ".product-title", wait)
            product_price = _extract_price(driver, wait)
            product_availability = _get_availability(driver, wait)

            if product_name and product_price:
                return {
                    "article": article,
                    "name": product_name,
                    "price": product_price,
                    "availability": product_availability,
                    "url": product_url,
                    "store": "telemart",
                }

        except TimeoutException:
            logger.warning("Product not found for article: %s", article)
            return None

    except Exception as e:
        logger.error("Error scraping product %s: %s", article, str(e))
        return None


def _get_element_text(
    driver: webdriver.Chrome, selector: str, wait: WebDriverWait
) -> Optional[str]:
    """Get text content of an element by CSS selector."""
    try:
        element = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, selector))
        )
        return element.text.strip()
    except TimeoutException:
        return None


def _extract_price(driver: webdriver.Chrome, wait: WebDriverWait) -> Optional[float]:
    """Extract and parse product price."""
    try:
        price_element = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".product-price .price"))
        )
        price_text = price_element.text.strip()

        # Remove currency symbols and spaces, extract numeric value
        price_clean = "".join(filter(lambda x: x.isdigit() or x == ".", price_text))
        return float(price_clean) if price_clean else None

    except (TimeoutException, ValueError):
        return None


def _get_availability(driver: webdriver.Chrome, wait: WebDriverWait) -> str:
    """Get product availability status."""
    try:
        availability_element = wait.until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, ".product-availability, .availability")
            )
        )
        return availability_element.text.strip()
    except TimeoutException:
        return "Unknown"


@app.task
def update_telemart_prices(articles: list) -> Dict[str, Any]:
    """
    Update prices for existing Telemart products.

    Args:
        articles (list): List of product articles to update

    Returns:
        Dict[str, Any]: Update results
    """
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
