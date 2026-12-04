import gzip
import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.core.config import settings
from app.domain.models.price_evidence import PriceEvidence
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import NotFoundError
from app.services.rrp_violations import below_rrp
from app.services.scrape_sample_service import SampleFile


async def capture_evidence(
    uow,
    link,
    rrp: Decimal | None,
    price: Decimal | None,
    available: bool,
    was_below: bool,
    page: str | None,
) -> bool:
    if not page or not below_rrp(price, available, rrp):
        return False
    if was_below and await uow.evidence.latest_price(link.item_id, link.partner_id) == price:
        return False
    content = page.encode("utf-8", errors="replace")[: settings.PRICE_EVIDENCE_MAX_KB * 1024]
    uow.evidence.add(
        PriceEvidence(
            item_id=link.item_id,
            partner_id=link.partner_id,
            link_id=link.id,
            url=link.partner_url[:500],
            price=price,
            rrp_price=rrp,
            page_gz=gzip.compress(content),
            page_size=len(content),
        )
    )
    return True


def _slug(value: str | None) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", value or "").strip("-")


class PriceEvidenceService:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def download(self, evidence_id: int) -> SampleFile:
        evidence = await self._uow.evidence.get_by_id(evidence_id)
        if not evidence:
            raise NotFoundError("Evidence not found")
        partner = await self._uow.partners.get_by_id(evidence.partner_id)
        item = await self._uow.items.get_by_id(evidence.item_id)
        parts = [_slug(partner.slug if partner else None), _slug(item.article if item else None)]
        stamp = evidence.captured_at.astimezone(UTC).strftime("%Y%m%d-%H%M")
        name = "-".join(p for p in parts if p) or "shop"
        return SampleFile(f"{name}-{stamp}.html", gzip.decompress(evidence.page_gz))

    async def purge_expired(self, now: datetime | None = None) -> int:
        days = settings.PRICE_EVIDENCE_RETENTION_DAYS
        if days <= 0:
            return 0
        cutoff = (now or datetime.now(UTC)) - timedelta(days=days)
        removed = await self._uow.evidence.purge_before(cutoff)
        await self._uow.commit()
        return removed
