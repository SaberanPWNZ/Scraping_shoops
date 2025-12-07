"""
Celery tasks for user-driven product URL scraping and matching.
These tasks handle the new architecture where users provide URLs.
"""
from celery import shared_task
from celery.utils.log import get_task_logger
import logging
from django.db import transaction
from checker.models import ProductURL, ProductData, URLMatch, TaskLog
from scraper.services.partner_detector import PartnerDetector
from scraper.services.matcher import ProductMatcher
from items.models import Item

logger = get_task_logger(__name__)


@shared_task
def scrape_product_url(product_url_id: int) -> dict:
    """
    Main task for scraping a user-provided URL.
    
    Flow:
    1. Detect partner from URL
    2. Get corresponding store scraper
    3. Scrape product data
    4. Create ProductData record
    5. Queue matching task
    
    Args:
        product_url_id: ID of ProductURL instance
        
    Returns:
        Dict with status and results
    """
    try:
        # Get the ProductURL instance
        product_url = ProductURL.objects.get(id=product_url_id)
        
        # Create/update TaskLog
        task_log = TaskLog.objects.create(
            product_url=product_url,
            task_type='scrape',
            status='processing',
            celery_task_id=scrape_product_url.request.id
        )
        
        logger.info(f"Starting scrape for URL: {product_url.url}")
        
        # Detect partner
        partner, product_id = PartnerDetector.detect_partner(product_url.url)
        
        if not partner:
            task_log.status = 'failed'
            task_log.error_message = 'Could not detect partner from URL'
            task_log.completed_at = __import__('django.utils.timezone', fromlist=['now']).now()
            task_log.save()
            
            product_url.is_processed = False
            product_url.save()
            
            return {
                'status': 'error',
                'message': 'Unknown partner',
                'product_url_id': product_url_id
            }
        
        # Update ProductURL with detected partner
        product_url.partner = partner
        product_url.save()
        
        logger.info(f"Detected partner: {partner}, Product ID: {product_id}")
        
        # TODO: Call store-specific scraper based on partner
        # For now, create a placeholder ProductData
        scraped_data = {
            'title': f'Product {product_id}',
            'article': product_id,
            'availability': 'unknown',
            'raw_data': {'partner': partner, 'product_id': product_id}
        }
        
        # Create ProductData record
        product_data, created = ProductData.objects.update_or_create(
            product_url=product_url,
            defaults={
                'title': scraped_data.get('title', ''),
                'article': scraped_data.get('article', ''),
                'availability': scraped_data.get('availability', ''),
                'raw_data': scraped_data.get('raw_data', {}),
            }
        )
        
        task_log.status = 'completed'
        task_log.result = {'product_data_id': product_data.id}
        task_log.completed_at = __import__('django.utils.timezone', fromlist=['now']).now()
        task_log.save()
        
        # Queue matching task
        match_products_with_catalog.delay(product_data.id)
        
        logger.info(f"Scrape completed for URL {product_url.url}")
        
        return {
            'status': 'success',
            'product_data_id': product_data.id,
            'partner': partner,
        }
        
    except ProductURL.DoesNotExist:
        logger.error(f"ProductURL not found: {product_url_id}")
        return {'status': 'error', 'message': 'ProductURL not found'}
    except Exception as e:
        logger.exception(f"Error scraping URL: {e}")
        try:
            task_log.status = 'failed'
            task_log.error_message = str(e)
            task_log.completed_at = __import__('django.utils.timezone', fromlist=['now']).now()
            task_log.save()
        except:
            pass
        return {'status': 'error', 'message': str(e)}


@shared_task
def match_products_with_catalog(product_data_id: int) -> dict:
    """
    Match scraped product data with catalog items.
    
    Flow:
    1. Get ProductData
    2. Search for matching catalog items
    3. Create URLMatch records with confidence scores
    4. Update ProductData with best match
    
    Args:
        product_data_id: ID of ProductData instance
        
    Returns:
        Dict with status and matches found
    """
    try:
        product_data = ProductData.objects.get(id=product_data_id)
        product_url = product_data.product_url
        
        # Create TaskLog
        task_log = TaskLog.objects.create(
            product_url=product_url,
            task_type='match',
            status='processing',
            celery_task_id=match_products_with_catalog.request.id
        )
        
        logger.info(f"Starting matching for ProductData: {product_data.title}")
        
        # Prepare product data for matching
        product_for_matching = {
            'title': product_data.title,
            'article': product_data.article,
            'ean': product_data.ean,
            'price': float(product_data.price or 0),
        }
        
        # Search for catalog items with similar SKU/EAN/title
        # Start with SKU/EAN search for exact matches
        catalog_items = Item.objects.all()
        
        if product_data.article:
            catalog_items = catalog_items.filter(article=product_data.article) | \
                           catalog_items.filter(article__icontains=product_data.article[:5])
        
        if product_data.ean and not catalog_items.exists():
            catalog_items = Item.objects.filter(ean=product_data.ean)
        
        # If still no results, use title-based search
        if not catalog_items.exists():
            import logging
            catalog_items = Item.objects.all()[:100]  # Limit to first 100 for performance
        
        matches_found = []
        
        # Match against all potential items
        for catalog_item in catalog_items:
            catalog_for_matching = {
                'name': catalog_item.name,
                'article': catalog_item.article,
                'ean': catalog_item.ean,
                'rrp_price': float(catalog_item.rrp_price or 0),
            }
            
            # Run matching algorithm
            match_result = ProductMatcher.match_product(product_for_matching, catalog_for_matching)
            
            # Only create URLMatch if confidence is above threshold
            if match_result['confidence_score'] >= 0.5:
                url_match = URLMatch.objects.create(
                    product_data=product_data,
                    item_id=catalog_item.id,
                    item_name=catalog_item.name,
                    confidence_score=match_result['confidence_score'],
                    confidence_level=match_result['confidence_level'],
                    match_reasons=match_result['match_reasons'],
                )
                matches_found.append({
                    'item_id': catalog_item.id,
                    'item_name': catalog_item.name,
                    'confidence': match_result['confidence_score'],
                    'level': match_result['confidence_level'],
                })
        
        task_log.status = 'completed'
        task_log.result = {
            'matches_found': len(matches_found),
            'best_match': matches_found[0] if matches_found else None,
        }
        task_log.completed_at = __import__('django.utils.timezone', fromlist=['now']).now()
        task_log.save()
        
        logger.info(f"Found {len(matches_found)} matches for {product_data.title}")
        
        return {
            'status': 'success',
            'matches_found': len(matches_found),
            'matches': matches_found[:5],  # Return top 5
        }
        
    except ProductData.DoesNotExist:
        logger.error(f"ProductData not found: {product_data_id}")
        return {'status': 'error', 'message': 'ProductData not found'}
    except Exception as e:
        logger.exception(f"Error matching products: {e}")
        try:
            task_log.status = 'failed'
            task_log.error_message = str(e)
            task_log.completed_at = __import__('django.utils.timezone', fromlist=['now']).now()
            task_log.save()
        except:
            pass
        return {'status': 'error', 'message': str(e)}


@shared_task
def batch_update_prices(sync_schedule_id: int = None) -> dict:
    """
    Batch update prices for all matched products.
    
    Can be called:
    - From sync schedule (periodic)
    - Manually for specific schedule
    
    Updates:
    - PartnerItem prices from ProductData
    - PriceHistory records
    
    Args:
        sync_schedule_id: Optional ID of SyncSchedule to process
        
    Returns:
        Dict with update statistics
    """
    try:
        logger.info("Starting batch price update")
        
        from datetime import datetime
        
        updates_count = 0
        errors_count = 0
        
        # Get all confirmed matches
        matches = URLMatch.objects.filter(is_confirmed=True).select_related('product_data')
        
        for match in matches:
            try:
                product_data = match.product_data
                
                # Skip if no price data
                if not product_data.price:
                    continue
                
                # Get corresponding partner item
                if not match.item_id:
                    continue
                
                from checker.models import PartnerItem, PriceHistory, Partner
                
                # For now, just log price updates
                # In full implementation, would update PartnerItem and create PriceHistory
                logger.info(f"Would update item {match.item_id} price to {product_data.price}")
                updates_count += 1
                
            except Exception as e:
                logger.warning(f"Error updating price for match {match.id}: {e}")
                errors_count += 1
        
        logger.info(f"Batch price update completed: {updates_count} updates, {errors_count} errors")
        
        return {
            'status': 'success',
            'updates_count': updates_count,
            'errors_count': errors_count,
        }
        
    except Exception as e:
        logger.exception(f"Error in batch price update: {e}")
        return {'status': 'error', 'message': str(e)}


@shared_task
def sync_user_catalog(user_id: int) -> dict:
    """
    Sync user's product URLs with catalog.
    
    Flow:
    1. Get all pending ProductURLs for user
    2. Scrape each URL
    3. Match with catalog
    4. Update sync schedule
    
    Args:
        user_id: ID of user to sync
        
    Returns:
        Dict with sync results
    """
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        user = User.objects.get(id=user_id)
        logger.info(f"Starting catalog sync for user: {user.username}")
        
        # Get pending URLs
        pending_urls = ProductURL.objects.filter(user=user, is_processed=False)
        
        scraped_count = 0
        matched_count = 0
        
        for product_url in pending_urls:
            try:
                # Scrape the URL
                result = scrape_product_url(product_url.id)
                
                if result['status'] == 'success':
                    scraped_count += 1
                    
            except Exception as e:
                logger.warning(f"Error syncing URL {product_url.url}: {e}")
        
        logger.info(f"Sync completed for user {user.username}: {scraped_count} URLs scraped")
        
        return {
            'status': 'success',
            'user_id': user_id,
            'urls_scraped': scraped_count,
            'matches_created': matched_count,
        }
        
    except Exception as e:
        logger.exception(f"Error syncing user catalog: {e}")
        return {'status': 'error', 'message': str(e)}
