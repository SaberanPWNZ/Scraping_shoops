import pytest
from decimal import Decimal
from unittest.mock import MagicMock, patch

from classes.store import BaseStore


@pytest.fixture
def mock_db():
    db = MagicMock()
    return db


@pytest.fixture
def store():
    return BaseStore(shop_url="https://test.com")


def _build_execute_chain(return_value):
    execute_mock = MagicMock()
    execute_mock.scalar_one_or_none.return_value = return_value
    return execute_mock


def _make_partner(name="Test Partner", partner_id=1):
    partner = MagicMock()
    partner.id = partner_id
    partner.name = name
    return partner


def _make_item(article, rrp_price, item_id=1):
    item = MagicMock()
    item.id = item_id
    item.article = article
    item.rrp_price = Decimal(str(rrp_price))
    return item


def _make_partner_item(article, price, item_id=1, partner_id=1):
    pi = MagicMock()
    pi.id = item_id
    pi.article = article
    pi.price = price
    pi.partner_id = partner_id
    return pi


def _setup_db_execute(mock_db, *return_values):
    mock_db.execute.side_effect = [_build_execute_chain(v) for v in return_values]


class TestSaveParsedData:
    def testCreatesPartnerItem(self, store, mock_db):
        partner = _make_partner()
        catalog_item = _make_item("CTL472", "79.99")
        _setup_db_execute(mock_db, partner, catalog_item, None, None, None)

        with patch("classes.store.get_sync_db", return_value=mock_db):
            store.save_parsed_data(
                partner_name="Test Partner",
                items=[{"article": "CTL472", "price": "89.99", "name": "Wacom One Small", "status": "в наявності", "url": "https://test.com/wacom-one"}],
                brand="WACOM",
            )

        mock_db.add.assert_called()
        mock_db.commit.assert_called()

    def testSkipsMissingCatalogItems(self, store, mock_db):
        partner = _make_partner()
        _setup_db_execute(mock_db, partner, None)

        with patch("classes.store.get_sync_db", return_value=mock_db):
            store.save_parsed_data(
                partner_name="Test Partner",
                items=[{"article": "NONEXISTENT", "price": "99.99", "name": "Unknown", "status": "в наявності", "url": ""}],
                brand="WACOM",
            )

        mock_db.add.assert_not_called()

    def testSkipsInvalidPrice(self, store, mock_db):
        partner = _make_partner()
        catalog_item = _make_item("CTL472", "79.99")
        _setup_db_execute(mock_db, partner, catalog_item)

        with patch("classes.store.get_sync_db", return_value=mock_db):
            store.save_parsed_data(
                partner_name="Test Partner",
                items=[{"article": "CTL472", "price": "invalid", "name": "Wacom One Small", "status": "в наявності", "url": ""}],
                brand="WACOM",
            )

        mock_db.add.assert_not_called()

    def testSkipsEmptyArticle(self, store, mock_db):
        partner = _make_partner()
        _setup_db_execute(mock_db, partner)

        with patch("classes.store.get_sync_db", return_value=mock_db):
            store.save_parsed_data(
                partner_name="Test Partner",
                items=[{"article": "", "price": "89.99", "name": "Wacom One Small", "status": "в наявності", "url": ""}],
                brand="WACOM",
            )

        mock_db.add.assert_not_called()

    def testNotifiesPriceChangeWhenUpdating(self, store, mock_db):
        partner = _make_partner()
        catalog_item = _make_item("CTL472", "79.99")
        existing_partner_item = _make_partner_item("CTL472", 79.99)
        _setup_db_execute(mock_db, partner, catalog_item, existing_partner_item, None, None)

        with patch("classes.store.get_sync_db", return_value=mock_db), \
             patch.object(store, "_notify_price_change") as mock_notify:
            store.save_parsed_data(
                partner_name="Test Partner",
                items=[{"article": "CTL472", "price": "89.99", "name": "Wacom One Small", "status": "в наявності", "url": ""}],
                brand="WACOM",
            )

        mock_notify.assert_called_once()

    def testNoNotificationWhenPriceUnchanged(self, store, mock_db):
        partner = _make_partner()
        catalog_item = _make_item("CTL472", "79.99")
        existing_partner_item = _make_partner_item("CTL472", 89.99)
        _setup_db_execute(mock_db, partner, catalog_item, existing_partner_item, None, None)

        with patch("classes.store.get_sync_db", return_value=mock_db), \
             patch.object(store, "_notify_price_change") as mock_notify:
            store.save_parsed_data(
                partner_name="Test Partner",
                items=[{"article": "CTL472", "price": "89.99", "name": "Wacom One Small", "status": "в наявності", "url": ""}],
                brand="WACOM",
            )

        mock_notify.assert_not_called()

    def testRollsBackOnError(self, store, mock_db):
        mock_db.execute.side_effect = RuntimeError("DB error")

        with patch("classes.store.get_sync_db", return_value=mock_db):
            store.save_parsed_data(
                partner_name="Test Partner",
                items=[{"article": "CTL472", "price": "89.99", "name": "Test", "status": "в наявності", "url": ""}],
                brand="WACOM",
            )

        mock_db.rollback.assert_called_once()
        mock_db.close.assert_called_once()

    def testCreatesNewPartnerIfNotExists(self, store, mock_db):
        _setup_db_execute(mock_db, None)

        with patch("classes.store.get_sync_db", return_value=mock_db):
            store.save_parsed_data(partner_name="New Partner", items=[], brand="WACOM")

        from app.domain.models.partner import Partner
        added = [c.args[0] for c in mock_db.add.call_args_list]
        assert any(isinstance(o, Partner) for o in added)

    def testSavesMultipleItems(self, store, mock_db):
        partner = _make_partner()
        item1 = _make_item("CTL472", "79.99", item_id=1)
        item2 = _make_item("CTL672", "99.99", item_id=2)
        _setup_db_execute(mock_db, partner, item1, None, None, None, item2, None, None, None)

        with patch("classes.store.get_sync_db", return_value=mock_db):
            store.save_parsed_data(
                partner_name="Test Partner",
                items=[
                    {"article": "CTL472", "price": "89.99", "name": "Wacom One Small", "status": "в наявності", "url": "https://test.com/small"},
                    {"article": "CTL672", "price": "109.99", "name": "Wacom One Medium", "status": "в наявності", "url": "https://test.com/medium"},
                ],
                brand="WACOM",
            )

        assert mock_db.add.call_count >= 2


class TestParseAvailability:
    def testInStockStatus(self, store):
        assert store._parse_availability("в наявності") is True

    def testOutOfStockStatus(self, store):
        assert store._parse_availability("немає в наявності") is False

    def testNoneStatus(self, store):
        assert store._parse_availability(None) is False

    def testBooleanTrue(self, store):
        assert store._parse_availability(True) is True

    def testBooleanFalse(self, store):
        assert store._parse_availability(False) is False

    def testMultipleInStockVariants(self, store):
        for status in ["доступно", "є", "in_stock", "in stock"]:
            assert store._parse_availability(status) is True


class TestCleanPrice:
    def testCleansPriceWithSpaces(self, store):
        assert store._clean_price("1 299 ₴") == "1299"

    def testCleansPriceWithDotAndComma(self, store):
        assert store._clean_price("89.99") == "8999"

    def testReturnsNoneForEmptyString(self, store):
        assert store._clean_price("") is None

    def testReturnsNoneForNone(self, store):
        assert store._clean_price(None) is None

    def testDigitsOnly(self, store):
        assert store._clean_price("1500") == "1500"


class TestExtractArticleFromTitle:
    def testExtractsArticleInParentheses(self, store):
        assert store._extract_article_from_title("Wacom One (CTL472)") == "CTL472"

    def testExtractsStandaloneArticleCode(self, store):
        result = store._extract_article_from_title("Wacom CTL672 tablet")
        assert result is not None

    def testReturnsNoneForPlainText(self, store):
        assert store._extract_article_from_title("no article here") is None
