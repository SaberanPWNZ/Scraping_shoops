"""
Tests for Classes.store module - scraper functionality
"""
from django.test import TestCase
from decimal import Decimal
from unittest.mock import patch, MagicMock

from items.models import Item, ItemPrice, ItemPartnerLink, Brand
from checker.models import Partner, PartnerItem
from Classes.store import BaseStore


class SaveParsedDataTests(TestCase):
    """Tests for BaseStore.save_parsed_data method"""

    def setUp(self):
        """Set up test data"""
        self.partner = Partner.objects.create(
            name="Test Partner",
            slug="test-partner"
        )
        
        self.brand = Brand.objects.create(name="WACOM")
        
        # Create items in catalog that match scraped articles
        self.item1 = Item.objects.create(
            name="Wacom One Small",
            article="CTL472",
            rrp_price=Decimal("79.99")
        )
        
        self.item2 = Item.objects.create(
            name="Wacom One Medium",
            article="CTL672",
            rrp_price=Decimal("99.99")
        )
        
        self.store = BaseStore(shop_url="https://test.com")

    def test_save_parsed_data_creates_partner_item(self):
        """Test that save_parsed_data creates PartnerItem"""
        items = [
            {
                'article': 'CTL472',
                'price': '89.99',
                'name': 'Wacom One Small',
                'status': 'в наявності',
                'url': 'https://test.com/wacom-one'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check that PartnerItem was created
        partner_items = PartnerItem.objects.filter(
            partner__name="Test Partner",
            article="CTL472"
        )
        self.assertEqual(partner_items.count(), 1)
        self.assertEqual(partner_items[0].price, 89.99)

    def test_save_parsed_data_creates_item_price(self):
        """Test that save_parsed_data creates ItemPrice"""
        items = [
            {
                'article': 'CTL472',
                'price': '89.99',
                'name': 'Wacom One Small',
                'status': 'в наявності',
                'url': 'https://test.com/wacom-one'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check that ItemPrice was created
        prices = ItemPrice.objects.filter(
            item=self.item1,
            partner__name="Test Partner"
        )
        self.assertEqual(prices.count(), 1)
        self.assertEqual(prices[0].price, Decimal("89.99"))
        self.assertTrue(prices[0].is_available)

    def test_save_parsed_data_creates_partner_link(self):
        """Test that save_parsed_data creates ItemPartnerLink"""
        items = [
            {
                'article': 'CTL472',
                'price': '89.99',
                'name': 'Wacom One Small',
                'status': 'в наявності',
                'url': 'https://test.com/wacom-one'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check that ItemPartnerLink was created
        links = ItemPartnerLink.objects.filter(
            item=self.item1,
            partner__name="Test Partner"
        )
        self.assertEqual(links.count(), 1)
        self.assertEqual(links[0].partner_article, "CTL472")
        self.assertTrue(links[0].is_active)

    def test_save_parsed_data_skips_missing_items(self):
        """Test that save_parsed_data skips items not in catalog"""
        items = [
            {
                'article': 'NONEXISTENT',
                'price': '99.99',
                'name': 'Unknown Item',
                'status': 'в наявності',
                'url': 'https://test.com/unknown'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check that no PartnerItem was created
        partner_items = PartnerItem.objects.filter(
            partner__name="Test Partner",
            article="NONEXISTENT"
        )
        self.assertEqual(partner_items.count(), 0)

    def test_save_parsed_data_handles_unavailable(self):
        """Test that save_parsed_data marks items as unavailable"""
        items = [
            {
                'article': 'CTL672',
                'price': '99.99',
                'name': 'Wacom One Medium',
                'status': 'Немає в наявності',
                'url': 'https://test.com/wacom-one-m'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check availability
        prices = ItemPrice.objects.filter(item=self.item2)
        self.assertEqual(prices.count(), 1)
        self.assertFalse(prices[0].is_available)

    def test_save_parsed_data_multiple_items(self):
        """Test saving multiple items at once"""
        items = [
            {
                'article': 'CTL472',
                'price': '89.99',
                'name': 'Wacom One Small',
                'status': 'в наявності',
                'url': 'https://test.com/small'
            },
            {
                'article': 'CTL672',
                'price': '109.99',
                'name': 'Wacom One Medium',
                'status': 'в наявності',
                'url': 'https://test.com/medium'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check both items were saved
        item_prices = ItemPrice.objects.filter(partner__name="Test Partner")
        self.assertEqual(item_prices.count(), 2)
        
        item_links = ItemPartnerLink.objects.filter(partner__name="Test Partner")
        self.assertEqual(item_links.count(), 2)

    def test_save_parsed_data_invalid_price(self):
        """Test that invalid prices are skipped"""
        items = [
            {
                'article': 'CTL472',
                'price': 'invalid_price',
                'name': 'Wacom One Small',
                'status': 'в наявності',
                'url': 'https://test.com/wacom'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check that no ItemPrice was created
        prices = ItemPrice.objects.filter(item=self.item1)
        self.assertEqual(prices.count(), 0)

    def test_save_parsed_data_empty_article(self):
        """Test that items without articles are skipped"""
        items = [
            {
                'article': '',
                'price': '89.99',
                'name': 'Wacom One Small',
                'status': 'в наявності',
                'url': 'https://test.com/wacom'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check that no PartnerItem was created
        partner_items = PartnerItem.objects.all()
        self.assertEqual(partner_items.count(), 0)

    def test_save_parsed_data_update_existing_price(self):
        """Test that existing prices are updated"""
        # Create initial price
        initial_price = ItemPrice.objects.create(
            item=self.item1,
            partner=self.partner,
            price=Decimal("79.99"),
            is_available=True
        )
        
        # Save new data for same item
        items = [
            {
                'article': 'CTL472',
                'price': '99.99',
                'name': 'Wacom One Small',
                'status': 'в наявності',
                'url': 'https://test.com/wacom'
            }
        ]
        
        self.store.save_parsed_data(
            partner_name="Test Partner",
            items=items,
            brand="WACOM"
        )
        
        # Check that price was updated, not duplicated
        prices = ItemPrice.objects.filter(item=self.item1)
        self.assertEqual(prices.count(), 1)
        self.assertEqual(prices[0].price, Decimal("99.99"))
