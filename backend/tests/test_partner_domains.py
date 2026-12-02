from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.dialects import postgresql

from app.domain.partner_domains import (
    domain_suffixes,
    is_valid_domain,
    name_matches_domain,
    normalize_domain,
)
from app.infrastructure.repositories.partner_domain_repository import PartnerDomainRepository
from app.services.errors import AlreadyExistsError, NotFoundError, UnprocessableError
from app.services.partner_domain_service import PartnerDomainService
from app.services.partner_service import PartnerService
from app.services.tracking_service import TrackingService
from tests.fakes import FakeUow
from tests.test_partner_service import RecordingQueue

ROZETKA = SimpleNamespace(id=1, name="Rozetka", slug="rozetka")
MOYO = SimpleNamespace(id=2, name="Moyo", slug="moyo")
WO = SimpleNamespace(id=3, name="WO", slug="wo")
STYLUS = SimpleNamespace(id=4, name="STYLUS", slug="stylus")
ALLO = SimpleNamespace(id=5, name="АЛЛО", slug="алло")


def _owned_by(partner):
    return SimpleNamespace(partner_id=partner.id, partner=partner)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("https://www.Rozetka.com.ua/ua/p1/", "rozetka.com.ua"),
        ("http://m.comfy.ua:8080/x?y=1", "m.comfy.ua"),
        ("WWW.moyo.ua", "moyo.ua"),
        ("https://user@stls.store/uk/", "stls.store"),
        ("not a url", ""),
        ("", ""),
    ],
)
def testNormalizeDomain(value, expected):
    assert normalize_domain(value) == expected


@pytest.mark.parametrize(
    "domain, valid",
    [
        ("rozetka.com.ua", True),
        ("алло.ua", True),
        ("localhost", False),
        ("-bad.ua", False),
        ("", False),
    ],
)
def testIsValidDomain(domain, valid):
    assert is_valid_domain(domain) is valid


def testDomainSuffixesSkipBareZone():
    assert domain_suffixes("m.rozetka.com.ua") == ["m.rozetka.com.ua", "rozetka.com.ua", "com.ua"]


@pytest.mark.parametrize(
    "domain, partner, matches",
    [
        ("rozetka.com.ua", ROZETKA, True),
        ("m.rozetka.com.ua", ROZETKA, True),
        ("rozetkashop.ua", ROZETKA, True),
        ("moyo.ua", ROZETKA, False),
        ("wo.ua", WO, True),
        ("wowstore.ua", WO, False),
        ("stls.store", STYLUS, False),
        ("allo.ua", ALLO, False),
        ("ua", ROZETKA, False),
    ],
)
def testNameMatchesDomain(domain, partner, matches):
    assert name_matches_domain(domain, partner.name, partner.slug) is matches


@pytest.mark.asyncio
async def testOwnerQueryPrefersMostSpecificDomain():
    db = AsyncMock()
    await PartnerDomainRepository(db).owner_of(["m.shop.ua", "shop.ua"])

    sql = str(db.execute.await_args.args[0].compile(dialect=postgresql.dialect()))
    assert "ORDER BY length(checker_partner_domain.domain) DESC" in sql
    assert "LIMIT" in sql


@pytest.mark.asyncio
async def testKnownDomainOfSamePartnerIsAllowedWithoutRecording():
    uow = FakeUow()
    uow.partner_domains.owner_of = AsyncMock(return_value=_owned_by(STYLUS))

    await PartnerDomainService(uow).ensure_link_allowed(STYLUS, "https://stls.store/uk/p/1")

    uow.partner_domains.owner_of.assert_awaited_once_with(["stls.store"])
    uow.partner_domains.ensure.assert_not_awaited()


@pytest.mark.asyncio
async def testDomainOfAnotherPartnerIsRejected():
    uow = FakeUow()
    uow.partner_domains.owner_of = AsyncMock(return_value=_owned_by(ROZETKA))

    with pytest.raises(UnprocessableError) as err:
        await PartnerDomainService(uow).ensure_link_allowed(MOYO, "https://rozetka.com.ua/p1/")

    assert err.value.status_code == 422
    assert "Rozetka" in err.value.detail and "Moyo" in err.value.detail


@pytest.mark.asyncio
async def testUnknownDomainMatchingNameIsRecorded():
    uow = FakeUow()

    await PartnerDomainService(uow).ensure_link_allowed(ROZETKA, "https://m.rozetka.com.ua/p1/")

    uow.partner_domains.ensure.assert_awaited_once_with(ROZETKA.id, "m.rozetka.com.ua")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "partner, url",
    [
        (MOYO, "https://shop.example.ua/p1/"),
        (WO, "https://wowstore.ua/p/"),
        (ALLO, "https://allo.ua/x/"),
    ],
)
async def testUnknownDomainNotMatchingNameIsRejected(partner, url):
    uow = FakeUow()

    with pytest.raises(UnprocessableError) as err:
        await PartnerDomainService(uow).ensure_link_allowed(partner, url)

    assert "налаштуваннях магазину" in err.value.detail
    uow.partner_domains.ensure.assert_not_awaited()


@pytest.mark.asyncio
async def testResolveUsesOwnerThenUniqueNameMatch():
    uow = FakeUow()
    uow.partners.list_by_name = AsyncMock(return_value=[MOYO, ROZETKA])
    service = PartnerDomainService(uow)

    uow.partner_domains.owner_of = AsyncMock(return_value=_owned_by(STYLUS))
    assert await service.resolve("https://stls.store/uk/") == ("stls.store", STYLUS)

    uow.partner_domains.owner_of = AsyncMock(return_value=None)
    assert await service.resolve("https://rozetka.com.ua/p/") == ("rozetka.com.ua", ROZETKA)
    assert await service.resolve("https://unknown.ua/p/") == ("unknown.ua", None)
    assert await service.resolve("garbage") == ("", None)


@pytest.mark.asyncio
async def testAddDomainNormalizesAndRejectsTakenOrInvalid():
    uow = FakeUow()
    uow.partners.get_by_id = AsyncMock(return_value=STYLUS)
    service = PartnerDomainService(uow)

    record = await service.add(STYLUS.id, "https://www.STLS.store/uk/")
    assert (record.partner_id, record.domain) == (STYLUS.id, "stls.store")
    uow.commit.assert_awaited_once()

    with pytest.raises(UnprocessableError):
        await service.add(STYLUS.id, "localhost")

    rozetka_domain = SimpleNamespace(
        partner_id=ROZETKA.id, partner=ROZETKA, domain="rozetka.com.ua"
    )
    uow.partner_domains.owner_of = AsyncMock(return_value=rozetka_domain)
    for taken in ("rozetka.com.ua", "m.rozetka.com.ua"):
        with pytest.raises(AlreadyExistsError) as err:
            await service.add(STYLUS.id, taken)
        assert "Rozetka" in err.value.detail

    uow.partners.get_by_id = AsyncMock(return_value=ROZETKA)
    sub = await service.add(ROZETKA.id, "m.rozetka.com.ua")
    assert sub.domain == "m.rozetka.com.ua"


@pytest.mark.asyncio
async def testDomainEndpointsRequireExistingPartner():
    service = PartnerDomainService(FakeUow())
    with pytest.raises(NotFoundError):
        await service.list(99)
    with pytest.raises(NotFoundError):
        await service.add(99, "shop.ua")


@pytest.mark.asyncio
async def testRemoveDomainOnlyFromItsPartner():
    uow = FakeUow()
    record = SimpleNamespace(id=7, partner_id=STYLUS.id)
    uow.partner_domains.get_by_id = AsyncMock(return_value=record)
    service = PartnerDomainService(uow)

    with pytest.raises(NotFoundError):
        await service.remove(ROZETKA.id, 7)
    uow.partner_domains.remove.assert_not_awaited()

    await service.remove(STYLUS.id, 7)
    uow.partner_domains.remove.assert_awaited_once_with(record)
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testCreateLinkWithForeignDomainIsRejectedBeforeCommit():
    uow = FakeUow()
    uow.partners.get_by_id = AsyncMock(return_value=MOYO)
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(article="A"))
    uow.partner_domains.owner_of = AsyncMock(return_value=_owned_by(ROZETKA))
    queue = RecordingQueue()

    with pytest.raises(UnprocessableError):
        await PartnerService(uow, queue).create_link(MOYO.id, 1, "https://rozetka.com.ua/p/", None)

    uow.links.add.assert_not_called()
    uow.commit.assert_not_awaited()
    assert queue.links == []


@pytest.mark.asyncio
async def testUpdateLinkUrlIsCheckedAgainstLinkPartner():
    uow = FakeUow()
    link = SimpleNamespace(
        id=9, item_id=1, partner_id=MOYO.id, partner_url="https://moyo.ua/a/", is_active=True
    )
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.partners.get_by_id = AsyncMock(return_value=MOYO)

    with pytest.raises(UnprocessableError):
        await PartnerService(uow, RecordingQueue()).update_link(9, "https://other.ua/b/", None)

    assert link.partner_url == "https://moyo.ua/a/"
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testTrackedUrlStoresResolvedPartnerSlug():
    uow = FakeUow()
    uow.product_urls.find_for_user = AsyncMock(return_value=None)
    uow.partners.list_by_name = AsyncMock(return_value=[ROZETKA, MOYO])

    tracked = await TrackingService(uow, _TrackingQueue()).add(1, "https://rozetka.com.ua/p1/")
    unknown = await TrackingService(uow, _TrackingQueue()).add(1, "https://nowhere.ua/p1/")

    assert tracked.url.partner == "rozetka"
    assert unknown.url.partner == "unknown"


@pytest.mark.asyncio
async def testLinkingTrackedUrlOfUnknownShopIsRejected():
    uow = FakeUow()
    uow.product_urls.get_by_id = AsyncMock(
        return_value=SimpleNamespace(
            id=1, user_id=1, is_processed=True, url="https://nowhere.ua/p/"
        )
    )
    uow.product_data.get_by_url = AsyncMock(return_value=SimpleNamespace(id=8, article=None))
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(id=5, name="Wacom"))
    uow.partners.list_by_name = AsyncMock(return_value=[ROZETKA])

    with pytest.raises(UnprocessableError):
        await TrackingService(uow, _TrackingQueue()).link(1, 1, 5)

    uow.partners.add.assert_not_called()
    uow.commit.assert_not_awaited()


class _TrackingQueue:
    def product_url(self, url_id: int) -> None:
        pass

    def link(self, link_id: int, run_id=None) -> None:
        pass
