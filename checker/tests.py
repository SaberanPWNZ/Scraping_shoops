from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient, APITestCase
from rest_framework import status
from django.utils import timezone

from checker.models import (
    ProductURL, ProductData, URLMatch, UserProductCatalog, 
    SyncSchedule, TaskLog
)
from items.models import Item

User = get_user_model()


def get_list_results(response_data):
    """Helper to extract results from paginated or non-paginated responses"""
    if isinstance(response_data, dict) and 'results' in response_data:
        return response_data['results']
    return response_data if isinstance(response_data, list) else [response_data]


class ProductURLAPITestCase(APITestCase):
    """Tests for Product URL API endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        self.other_user = User.objects.create_user(
            email='other@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
    
    def test_list_product_urls_requires_authentication(self):
        """Test that list endpoint requires authentication"""
        self.client.force_authenticate(user=None)
        response = self.client.get('/checker/api/product-urls/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_create_product_url(self):
        """Test creating a new product URL"""
        data = {
            'url': 'https://rozetka.com.ua/p12345678/'
        }
        response = self.client.post('/checker/api/product-urls/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['url'], data['url'])
        self.assertEqual(response.data['user'], self.user.id)
    
    def test_list_product_urls_filtered_by_user(self):
        """Test that users only see their own URLs"""
        # Create URL for user1
        url1 = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        # Create URL for user2
        url2 = ProductURL.objects.create(
            user=self.other_user,
            url='https://moyo.ua/p87654321/',
            partner='moyo'
        )
        
        response = self.client.get('/checker/api/product-urls/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], url1.id)
    
    def test_retrieve_product_url(self):
        """Test retrieving a single product URL"""
        url = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        response = self.client.get(f'/checker/api/product-urls/{url.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], url.id)
    
    def test_update_product_url(self):
        """Test updating a product URL"""
        url = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        data = {'url': 'https://rozetka.com.ua/p87654321/'}
        response = self.client.put(f'/checker/api/product-urls/{url.id}/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['url'], data['url'])
    
    def test_delete_product_url(self):
        """Test deleting a product URL"""
        url = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        response = self.client.delete(f'/checker/api/product-urls/{url.id}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(ProductURL.objects.filter(id=url.id).exists())
    
    def test_cannot_update_other_user_url(self):
        """Test that users cannot update other users' URLs"""
        url = ProductURL.objects.create(
            user=self.other_user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        data = {'url': 'https://rozetka.com.ua/p87654321/'}
        response = self.client.put(f'/checker/api/product-urls/{url.id}/', data, format='json')
        # Will be 404 because user can't see other user's URLs in the queryset
        self.assertIn(response.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])
    
    def test_filter_by_is_processed(self):
        """Test filtering URLs by processing status"""
        url1 = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p1/',
            partner='rozetka',
            is_processed=True
        )
        url2 = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p2/',
            partner='rozetka',
            is_processed=False
        )
        
        response = self.client.get('/checker/api/product-urls/?is_processed=false')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], url2.id)
    
    def test_search_in_url(self):
        """Test searching in URL field"""
        url1 = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        url2 = ProductURL.objects.create(
            user=self.user,
            url='https://moyo.ua/p87654321/',
            partner='moyo'
        )
        
        response = self.client.get('/checker/api/product-urls/?search=rozetka')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], url1.id)


class ProductDataAPITestCase(APITestCase):
    """Tests for Product Data (read-only) API endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        self.other_user = User.objects.create_user(
            email='other@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
    
    def test_list_product_data(self):
        """Test listing scraped product data"""
        url = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        data = ProductData.objects.create(
            product_url=url,
            title='Samsung Galaxy S24',
            price=25999.00,
            article='SM-S911B'
        )
        
        response = self.client.get('/checker/api/product-data/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], data.id)
    
    def test_product_data_read_only(self):
        """Test that product data endpoints are read-only"""
        response = self.client.post('/checker/api/product-data/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
    
    def test_product_data_filtered_by_user(self):
        """Test that users only see data from their URLs"""
        url1 = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p1/',
            partner='rozetka'
        )
        url2 = ProductURL.objects.create(
            user=self.other_user,
            url='https://rozetka.com.ua/p2/',
            partner='rozetka'
        )
        
        data1 = ProductData.objects.create(
            product_url=url1,
            title='Product 1',
            price=100.00,
            article='ART1'
        )
        data2 = ProductData.objects.create(
            product_url=url2,
            title='Product 2',
            price=200.00,
            article='ART2'
        )
        
        response = self.client.get('/checker/api/product-data/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], data1.id)
    
    def test_search_product_data(self):
        """Test searching product data"""
        url1 = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p11111111/',
            partner='rozetka'
        )
        url2 = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        data1 = ProductData.objects.create(
            product_url=url1,
            title='Samsung Galaxy S24',
            price=25999.00,
            article='SM-S911B',
            ean='8806095590944'
        )
        data2 = ProductData.objects.create(
            product_url=url2,
            title='Apple iPhone 15',
            price=35999.00,
            article='IPHONE15',
            ean='190199999999'
        )
        
        response = self.client.get('/checker/api/product-data/?search=Samsung')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], data1.id)


class URLMatchAPITestCase(APITestCase):
    """Tests for URL Match API endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
        
        # Create catalog item
        self.item = Item.objects.create(
            name='Samsung Galaxy S24',
            article='SM-S911B'
        )
        
        # Create product URL and data
        self.url = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
        self.product_data = ProductData.objects.create(
            product_url=self.url,
            title='Samsung Galaxy S24',
            price=25999.00,
            article='SM-S911B'
        )
    
    def test_confirm_match(self):
        """Test confirming a product match"""
        match = URLMatch.objects.create(
            product_data=self.product_data,
            item_id=self.item.id,
            item_name=self.item.name,
            confidence_level='high',
            confidence_score=0.95,
            match_reasons=['sku_match', 'title_similarity']
        )
        
        response = self.client.post(f'/checker/api/matches/{match.id}/confirm/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_confirmed'])
        self.assertEqual(response.data['confirmed_by'], self.user.id)
    
    def test_reject_match(self):
        """Test rejecting a product match"""
        match = URLMatch.objects.create(
            product_data=self.product_data,
            item_id=self.item.id,
            item_name=self.item.name,
            confidence_level='low',
            confidence_score=0.45,
            match_reasons=['title_partial']
        )
        
        response = self.client.post(f'/checker/api/matches/{match.id}/reject/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(URLMatch.objects.filter(id=match.id).exists())
    
    def test_list_matches_filtered_by_user(self):
        """Test that users only see matches from their URLs"""
        match = URLMatch.objects.create(
            product_data=self.product_data,
            item_id=self.item.id,
            item_name=self.item.name,
            confidence_level='high',
            confidence_score=0.95,
            match_reasons=['sku_match']
        )
        
        response = self.client.get('/checker/api/matches/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Handle paginated response
        if 'results' in response.data:
            self.assertEqual(len(response.data['results']), 1)
            self.assertEqual(response.data['results'][0]['id'], match.id)
        else:
            # Non-paginated response
            self.assertEqual(len(response.data), 1)
    
    def test_filter_matches_by_confidence(self):
        """Test filtering matches by confidence level"""
        match1 = URLMatch.objects.create(
            product_data=self.product_data,
            item_id=self.item.id,
            item_name=self.item.name,
            confidence_level='high',
            confidence_score=0.95,
            match_reasons=['sku_match']
        )
        
        response = self.client.get('/checker/api/matches/?confidence_level=high')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Handle both paginated and non-paginated responses
        if 'results' in response.data:
            self.assertEqual(len(response.data['results']), 1)
        else:
            self.assertEqual(len(response.data), 1)
        
        response = self.client.get('/checker/api/matches/?confidence_level=low')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        if 'results' in response.data:
            self.assertEqual(len(response.data['results']), 0)
        else:
            self.assertEqual(len(response.data), 0)


class UserProductCatalogAPITestCase(APITestCase):
    """Tests for User Product Catalog API endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        self.other_user = User.objects.create_user(
            email='other@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
    
    def test_create_catalog(self):
        """Test creating a new catalog"""
        data = {
            'name': 'Q4 2024 Import',
            'description': 'Products imported from supplier',
            'is_active': True
        }
        response = self.client.post('/checker/api/catalogs/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], data['name'])
        self.assertEqual(response.data['user'], self.user.id)
    
    def test_list_catalogs_filtered_by_user(self):
        """Test that users only see their own catalogs"""
        catalog1 = UserProductCatalog.objects.create(
            user=self.user,
            name='Catalog 1'
        )
        catalog2 = UserProductCatalog.objects.create(
            user=self.other_user,
            name='Catalog 2'
        )
        
        response = self.client.get('/checker/api/catalogs/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], catalog1.id)
    
    def test_update_catalog(self):
        """Test updating a catalog"""
        catalog = UserProductCatalog.objects.create(
            user=self.user,
            name='Original Name',
            is_active=True
        )
        
        data = {'name': 'Updated Name', 'is_active': False}
        response = self.client.put(f'/checker/api/catalogs/{catalog.id}/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], 'Updated Name')
        self.assertFalse(response.data['is_active'])
    
    def test_delete_catalog(self):
        """Test deleting a catalog"""
        catalog = UserProductCatalog.objects.create(
            user=self.user,
            name='Test Catalog'
        )
        
        response = self.client.delete(f'/checker/api/catalogs/{catalog.id}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(UserProductCatalog.objects.filter(id=catalog.id).exists())


class SyncScheduleAPITestCase(APITestCase):
    """Tests for Sync Schedule API endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
        
        self.catalog = UserProductCatalog.objects.create(
            user=self.user,
            name='Test Catalog'
        )
    
    def test_create_sync_schedule(self):
        """Test creating a new sync schedule"""
        data = {
            'catalog': self.catalog.id,
            'frequency': 'daily',
            'is_active': True
        }
        response = self.client.post('/checker/api/sync-schedules/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['frequency'], 'daily')
        self.assertEqual(response.data['user'], self.user.id)
    
    def test_list_sync_schedules(self):
        """Test listing sync schedules"""
        schedule = SyncSchedule.objects.create(
            user=self.user,
            catalog=self.catalog,
            frequency='daily'
        )
        
        response = self.client.get('/checker/api/sync-schedules/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], schedule.id)
    
    def test_update_sync_schedule(self):
        """Test updating a sync schedule"""
        schedule = SyncSchedule.objects.create(
            user=self.user,
            catalog=self.catalog,
            frequency='daily'
        )
        
        data = {'frequency': 'weekly', 'catalog': self.catalog.id}
        response = self.client.patch(f'/checker/api/sync-schedules/{schedule.id}/', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['frequency'], 'weekly')


class TaskLogAPITestCase(APITestCase):
    """Tests for Task Log API endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        self.other_user = User.objects.create_user(
            email='other@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
        
        self.url = ProductURL.objects.create(
            user=self.user,
            url='https://rozetka.com.ua/p12345678/',
            partner='rozetka'
        )
    
    def test_list_task_logs(self):
        """Test listing task logs"""
        log = TaskLog.objects.create(
            product_url=self.url,
            task_type='scrape',
            status='completed'
        )
        
        response = self.client.get('/checker/api/task-logs/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
    
    def test_task_logs_read_only(self):
        """Test that task logs are read-only"""
        response = self.client.post('/checker/api/task-logs/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
    
    def test_task_logs_filtered_by_user(self):
        """Test that users only see logs from their URLs"""
        url_other = ProductURL.objects.create(
            user=self.other_user,
            url='https://rozetka.com.ua/p87654321/',
            partner='rozetka'
        )
        
        log1 = TaskLog.objects.create(
            product_url=self.url,
            task_type='scrape',
            status='completed'
        )
        log2 = TaskLog.objects.create(
            product_url=url_other,
            task_type='scrape',
            status='completed'
        )
        
        response = self.client.get('/checker/api/task-logs/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], log1.id)
    
    def test_filter_task_logs_by_status(self):
        """Test filtering task logs by status"""
        log1 = TaskLog.objects.create(
            product_url=self.url,
            task_type='scrape',
            status='completed'
        )
        log2 = TaskLog.objects.create(
            product_url=self.url,
            task_type='scrape',
            status='failed'
        )
        
        response = self.client.get('/checker/api/task-logs/?status=completed')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = get_list_results(response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['status'], 'completed')


class PermissionsTestCase(APITestCase):
    """Tests for permission checks"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.client = APIClient()
        self.user1 = User.objects.create_user(
            email='user1@example.com',
            password='testpass123'
        )
        self.user2 = User.objects.create_user(
            email='user2@example.com',
            password='testpass123'
        )
    
    def test_unauthenticated_access_denied(self):
        """Test that unauthenticated users cannot access endpoints"""
        response = self.client.get('/checker/api/product-urls/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_user_cannot_modify_other_user_objects(self):
        """Test that users cannot modify other users' objects"""
        self.client.force_authenticate(user=self.user1)
        
        url = ProductURL.objects.create(
            user=self.user1,
            url='https://rozetka.com.ua/p1/',
            partner='rozetka'
        )
        
        self.client.force_authenticate(user=self.user2)
        data = {'url': 'https://rozetka.com.ua/p2/'}
        response = self.client.put(f'/checker/api/product-urls/{url.id}/', data, format='json')
        # Will be 404 because user can't see other user's URLs in the queryset
        self.assertIn(response.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])
