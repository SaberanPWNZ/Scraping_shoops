import asyncio
import gzip
import os
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from urllib.parse import urlsplit

from sqlalchemy import text

from app.core import database
from app.core.config import settings
from app.core.security import get_password_hash
from app.domain.models.item import (
    Item,
    ItemPartnerLink,
    ItemPrice,
    ItemPriceHistory,
    ItemRrpHistory,
)
from app.domain.models.partner import Partner, PartnerDomain
from app.domain.models.price_evidence import PriceEvidence
from app.domain.models.user import User

ADMIN_EMAIL = "admin@e2e.pricepulse.com.ua"
VIEWER_EMAIL = "viewer@e2e.pricepulse.com.ua"
PENDING_EMAIL = "pending@e2e.pricepulse.com.ua"
PASSWORD = "E2e-Passw0rd!"
EVIDENCE_PAGE = "<html><body>Wacom Intuos S — 4 100 ₴</body></html>".encode()

PARTNERS = [
    ("Rozetka", "rozetka", "https://rozetka.com.ua"),
    ("Citrus", "citrus", "https://www.ctrs.com.ua"),
    ("Епіцентр", "епіцентр", "https://epicentrk.ua"),
]

ITEMS = [
    ("Wacom Intuos S", "CTL-S", "4999", "4200"),
    ("Wacom Intuos M", "CTL-M", "6999", "5900"),
    ("XP-Pen Deco 01", "XP-D01", "2999", "2500"),
]

PRICES = [
    ("CTL-S", "rozetka", "4799", True, [(120, "5299"), (60, "4999"), (6, "4799")]),
    ("CTL-S", "citrus", "4999", True, [(90, "5099"), (30, "4999")]),
    ("CTL-S", "епіцентр", "4100", True, [(80, "4999"), (20, "4300"), (3, "4100")]),
    ("CTL-M", "епіцентр", "6999", False, [(60, "6999")]),
    ("XP-D01", "rozetka", "2999", True, [(40, "3199"), (10, "2999")]),
]


def _users() -> list[User]:
    password = get_password_hash(PASSWORD)
    common = {"password": password, "is_active": True}
    return [
        User(
            email=ADMIN_EMAIL,
            first_name="Admin",
            is_approved=True,
            is_staff=True,
            is_superuser=True,
            **common,
        ),
        User(email=VIEWER_EMAIL, first_name="Viewer", is_approved=True, **common),
        User(email=PENDING_EMAIL, first_name="Pending", is_approved=False, **common),
    ]


async def seed() -> None:
    now = datetime.now(UTC)
    async with database.AsyncSessionLocal() as session:
        tables = (
            await session.execute(
                text(
                    "SELECT string_agg(quote_ident(tablename), ', ') FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                )
            )
        ).scalar_one()
        await session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))

        session.add_all(_users())
        partners = {
            slug: Partner(name=name, slug=slug, is_active=True, web_site=site)
            for name, slug, site in PARTNERS
        }
        items = {
            article: Item(
                name=name,
                article=article,
                rrp_price=Decimal(rrp),
                wholesale_price=Decimal(wholesale),
            )
            for name, article, rrp, wholesale in ITEMS
        }
        session.add_all([*partners.values(), *items.values()])
        await session.flush()
        session.add_all(
            PartnerDomain(
                partner_id=partner.id, domain=urlsplit(partner.web_site).netloc.removeprefix("www.")
            )
            for partner in partners.values()
        )

        for article, slug, price, available, history in PRICES:
            item, partner = items[article], partners[slug]
            session.add(
                ItemPartnerLink(
                    item_id=item.id,
                    partner_id=partner.id,
                    partner_url=f"{partner.web_site}/p/{article.lower()}/",
                    partner_article=article,
                )
            )
            session.add(
                ItemPrice(
                    item_id=item.id,
                    partner_id=partner.id,
                    price=Decimal(price),
                    is_available=available,
                    last_checked=now,
                )
            )
            session.add_all(
                ItemPriceHistory(
                    item_id=item.id,
                    partner_id=partner.id,
                    price=Decimal(value),
                    is_available=True,
                    recorded_at=now - timedelta(days=days_ago),
                )
                for days_ago, value in history
            )
        tablet, epicentr = items["CTL-S"], partners["епіцентр"]
        session.add(
            ItemRrpHistory(
                item_id=tablet.id,
                rrp_price=tablet.rrp_price,
                valid_from=now - timedelta(days=45),
            )
        )
        session.add(
            PriceEvidence(
                item_id=tablet.id,
                partner_id=epicentr.id,
                url=f"{epicentr.web_site}/p/ctl-s/",
                price=Decimal("4100"),
                rrp_price=tablet.rrp_price,
                page_gz=gzip.compress(EVIDENCE_PAGE),
                page_size=len(EVIDENCE_PAGE),
                captured_at=now - timedelta(days=3),
            )
        )
        await session.commit()


def main() -> None:
    # Wipes every table: refuse unless the caller explicitly marks the database as disposable.
    if os.environ.get("E2E_ALLOW_WIPE") != "1":
        sys.exit(f"Refusing to wipe {settings.POSTGRES_DB}: set E2E_ALLOW_WIPE=1")
    asyncio.run(seed())
    print(f"Seeded {settings.POSTGRES_DB}: {len(ITEMS)} items, {len(PRICES)} links")


if __name__ == "__main__":
    main()
