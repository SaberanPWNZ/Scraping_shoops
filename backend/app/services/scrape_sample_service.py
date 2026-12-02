import gzip
import re
from dataclasses import dataclass

from app.domain.models.partner import Partner
from app.domain.models.scrape_sample import ScrapeSample
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import NotFoundError


@dataclass(frozen=True)
class SampleFile:
    filename: str
    content: bytes


class ScrapeSampleService:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def list_recent(self) -> list[tuple[ScrapeSample, Partner]]:
        return await self._uow.scrape_samples.list_recent()

    async def download(self, sample_id: int) -> SampleFile:
        sample = await self._uow.scrape_samples.get_by_id(sample_id)
        if not sample:
            raise NotFoundError("Scrape sample not found")
        partner = await self._uow.partners.get_by_id(sample.partner_id)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "-", partner.slug if partner else "").strip("-")
        stamp = sample.created_at.strftime("%Y%m%d-%H%M")
        return SampleFile(f"{slug or 'shop'}-{stamp}.html", gzip.decompress(sample.page_gz))
