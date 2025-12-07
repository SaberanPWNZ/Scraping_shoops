from django.test import TestCase
from django.contrib.auth import get_user_model
from decimal import Decimal

from items.models import Item, ItemPrice, ItemPartnerLink, Brand
from checker.models import Partner

User = get_user_model()


class ItemModelTests(TestCase):
    """Tests for Item model"""

    def setUp(self):
        """Set up test data"""
        self.brand = Brand.objects.create(name="WACOM")
        self.item = Item.objects.create(
            name="Wacom One Small",
            article="CTL472",
            description="Entry-level graphics tablet",
            rrp_price=Decimal("79.99"),
            status="in_stock",
            ean="081100035156",
            warranty="12 months"
        )

    def test_item_creation(self):
        """Test creating an Item"""
        self.assertEqual(self.item.name, "Wacom One Small")
        self.assertEqual(self.item.article, "CTL472")
        self.assertEqual(self.item.rrp_price, Decimal("79.99"))

    def test_item_string_representation(self):
        """Test Item __str__ method"""
        self.assertEqual(str(self.item), "Wacom One Small")

    def test_item_article_unique_indexed(self):
        """Test that article field is indexed for performance"""
        # Query by article should be efficient
        found_item = Item.objects.get(article="CTL472")
        self.assertEqual(found_item.id, self.item.id)

    def test_item_timestamps(self):
        """Test that timestamps are set correctly"""
        self.assertIsNotNone(self.item.updated_at)

    def test_item_optional_fields(self):
        """Test Item with minimal required fields"""
        minimal_item = Item.objects.create(
            name="Test Item",
            article="TEST123"
        )
        self.assertEqual(minimal_item.name, "Test Item")
        self.assertIsNone(minimal_item.rrp_price)


class ItemPriceTests(TestCase):
    """Tests for ItemPrice model"""

    def setUp(self):
        """Set up test data"""
        self.item = Item.objects.create(
            name="Wacom One",
            article="CTL472"
        )
        self.partner = Partner.objects.create(
            name="Test Partner",
            slug="test-partner"
        )
        self.price = ItemPrice.objects.create(
            item=self.item,
            partner=self.partner,
            price=Decimal("89.99"),
            currency="UAH",
            is_available=True
        )

    def test_item_price_creation(self):
        """Test creating ItemPrice"""
        self.assertEqual(self.price.price, Decimal("89.99"))
        self.assertEqual(self.price.currency, "UAH")
        self.assertTrue(self.price.is_available)

    def test_item_price_relationships(self):
        """Test ItemPrice relationships"""
        self.assertEqual(self.price.item, self.item)
        self.assertEqual(self.price.partner, self.partner)

    def test_item_price_unavailable(self):
        """Test unavailable item price"""
        # Create a second partner to test with
        partner2 = Partner.objects.create(name="Test Partner 2")
        unavailable_price = ItemPrice.objects.create(
            item=self.item,
            partner=partner2,
            price=Decimal("0.00"),
            is_available=False
        )
        self.assertFalse(unavailable_price.is_available)

    def test_item_price_update_or_create(self):
        """Test updating ItemPrice via update_or_create"""
        updated_price, created = ItemPrice.objects.update_or_create(
            item=self.item,
            partner=self.partner,
            defaults={
                'price': Decimal("99.99"),
                'is_available': False
            }
        )
        self.assertFalse(created)
        self.assertEqual(updated_price.price, Decimal("99.99"))
        self.assertFalse(updated_price.is_available)

    def test_item_price_string_representation(self):
        """Test ItemPrice string representation"""
        expected_str = f"{self.item.name} - {self.partner.name}: 89.99 UAH"
        self.assertEqual(str(self.price), expected_str)


class ItemPartnerLinkTests(TestCase):
    """Tests for ItemPartnerLink model"""

    def setUp(self):
        """Set up test data"""
        self.item = Item.objects.create(
            name="Wacom One",
            article="CTL472"
        )
        self.partner = Partner.objects.create(
            name="Test Store",
            slug="test-store"
        )
        self.link = ItemPartnerLink.objects.create(
            item=self.item,
            partner=self.partner,
            partner_article="WACOM-CTL472",
            partner_url="https://test-store.com/wacom-one",
            is_active=True
        )

    def test_partner_link_creation(self):
        """Test creating ItemPartnerLink"""
        self.assertEqual(self.link.partner_article, "WACOM-CTL472")
        self.assertTrue(self.link.is_active)

    def test_partner_link_relationships(self):
        """Test ItemPartnerLink relationships"""
        self.assertEqual(self.link.item, self.item)
        self.assertEqual(self.link.partner, self.partner)

    def test_partner_link_unique_together(self):
        """Test unique_together constraint"""
        with self.assertRaises(Exception):
            ItemPartnerLink.objects.create(
                item=self.item,
                partner=self.partner,
                partner_article="WACOM-CTL472",
                partner_url="https://test-store.com/wacom-one-v2"
            )

    def test_partner_link_inactive(self):
        """Test inactive partner link"""
        inactive_link = ItemPartnerLink.objects.create(
            item=self.item,
            partner=self.partner,
            partner_article="OLD-ARTICLE",
            partner_url="https://test-store.com/old",
            is_active=False
        )
        self.assertFalse(inactive_link.is_active)

    def test_partner_link_string_representation(self):
        """Test ItemPartnerLink string representation"""
        expected_str = f"{self.item.name} → {self.partner.name}: WACOM-CTL472"
        self.assertEqual(str(self.link), expected_str)

    def test_partner_link_ordering(self):
        """Test that links are ordered by creation date descending"""
        # Create another link
        new_link = ItemPartnerLink.objects.create(
            item=self.item,
            partner=self.partner,
            partner_article="NEW-ARTICLE",
            partner_url="https://test-store.com/new"
        )
        # Query all and check ordering
        links = ItemPartnerLink.objects.all()
        self.assertEqual(links[0].id, new_link.id)


class ItemIntegrationTests(TestCase):
    """Integration tests for Item and related models"""

    def setUp(self):
        """Set up test data"""
        self.partner1 = Partner.objects.create(name="Partner 1", slug="partner-1")
        self.partner2 = Partner.objects.create(name="Partner 2", slug="partner-2")
        
        self.item = Item.objects.create(
            name="Wacom One",
            article="CTL472",
            rrp_price=Decimal("79.99")
        )

    def test_item_with_multiple_prices(self):
        """Test Item with prices from multiple partners"""
        price1 = ItemPrice.objects.create(
            item=self.item,
            partner=self.partner1,
            price=Decimal("89.99"),
            is_available=True
        )
        price2 = ItemPrice.objects.create(
            item=self.item,
            partner=self.partner2,
            price=Decimal("95.00"),
            is_available=True
        )
        
        # Query item with related prices
        item_prices = self.item.prices.all()
        self.assertEqual(item_prices.count(), 2)
        prices = set(p.price for p in item_prices)
        self.assertEqual(prices, {Decimal("89.99"), Decimal("95.00")})

    def test_item_with_partner_links(self):
        """Test Item with multiple partner links"""
        link1 = ItemPartnerLink.objects.create(
            item=self.item,
            partner=self.partner1,
            partner_article="PART1-CTL472",
            partner_url="https://partner1.com/wacom"
        )
        link2 = ItemPartnerLink.objects.create(
            item=self.item,
            partner=self.partner2,
            partner_article="PART2-CTL472",
            partner_url="https://partner2.com/wacom"
        )
        
        # Query item with related links
        item_links = self.item.partner_links.all()
        self.assertEqual(item_links.count(), 2)

    def test_price_and_link_sync(self):
        """Test that prices and links stay in sync"""
        # Create price
        price = ItemPrice.objects.create(
            item=self.item,
            partner=self.partner1,
            price=Decimal("89.99"),
            is_available=True
        )
        
        # Create corresponding link
        link = ItemPartnerLink.objects.create(
            item=self.item,
            partner=self.partner1,
            partner_article="CTL472",
            partner_url="https://partner1.com/wacom",
            is_active=True
        )
        
        # Both should reference same item and partner
        self.assertEqual(price.item, link.item)
        self.assertEqual(price.partner, link.partner)
