from fastapi import APIRouter, Depends, Query, status

from app.api.current_user import get_current_staff_user, get_current_user
from app.api.deps import (
    get_partner_domain_service,
    get_partner_report_service,
    get_partner_service,
    get_price_evidence_service,
    get_scrape_sample_service,
)
from app.api.responses import csv_download, file_download
from app.domain.models.user import User
from app.schemas.common import QueuedOut
from app.schemas.partner import (
    LinkCreate,
    LinkOut,
    LinkProblemOut,
    LinkUpdate,
    PartnerCreate,
    PartnerDetailOut,
    PartnerDomainCreate,
    PartnerDomainOut,
    PartnerItemOut,
    PartnerOut,
    PartnerReportOut,
    PartnerResolveOut,
    PartnerUpdate,
    ScrapeSampleOut,
)
from app.services import exports
from app.services.partner_domain_service import PartnerDomainService
from app.services.partner_report import MAX_WEEKS, PartnerReportService
from app.services.partner_service import PartnerService
from app.services.price_evidence import PriceEvidenceService
from app.services.scrape_sample_service import ScrapeSampleService

router = APIRouter()


@router.get("/", response_model=list[PartnerOut])
async def list_partners(service: PartnerService = Depends(get_partner_service)):
    return [PartnerOut.from_orm_with_logo(p) for p in await service.list()]


@router.post("/", response_model=PartnerOut, status_code=status.HTTP_201_CREATED)
async def create_partner(
    body: PartnerCreate,
    current_user: User = Depends(get_current_staff_user),
    service: PartnerService = Depends(get_partner_service),
):
    return PartnerOut.from_orm_with_logo(await service.create(body.name, body.web_site))


@router.delete("/links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_link(
    link_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: PartnerService = Depends(get_partner_service),
):
    await service.delete_link(link_id)


@router.get("/links/problems", response_model=list[LinkProblemOut])
async def list_problem_links(
    current_user: User = Depends(get_current_user),
    service: PartnerService = Depends(get_partner_service),
):
    return [LinkProblemOut.from_row(row) for row in await service.problem_links()]


@router.get("/scrape-samples", response_model=list[ScrapeSampleOut])
async def list_scrape_samples(
    current_user: User = Depends(get_current_staff_user),
    service: ScrapeSampleService = Depends(get_scrape_sample_service),
):
    return [ScrapeSampleOut.from_row(row) for row in await service.list_recent()]


@router.get("/scrape-samples/{sample_id}/download")
async def download_scrape_sample(
    sample_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: ScrapeSampleService = Depends(get_scrape_sample_service),
):
    sample = await service.download(sample_id)
    return file_download(sample.content, sample.filename)


@router.get("/evidence/{evidence_id}/download")
async def download_price_evidence(
    evidence_id: int,
    current_user: User = Depends(get_current_user),
    service: PriceEvidenceService = Depends(get_price_evidence_service),
):
    page = await service.download(evidence_id)
    return file_download(page.content, page.filename)


@router.put("/links/{link_id}", response_model=LinkOut)
async def update_link(
    link_id: int,
    body: LinkUpdate,
    current_user: User = Depends(get_current_staff_user),
    service: PartnerService = Depends(get_partner_service),
):
    return await service.update_link(link_id, body.partner_url, body.partner_article)


@router.get("/resolve", response_model=PartnerResolveOut)
async def resolve_partner(
    url: str = Query(..., max_length=2000),
    current_user: User = Depends(get_current_user),
    domains: PartnerDomainService = Depends(get_partner_domain_service),
):
    domain, partner = await domains.resolve(url)
    return PartnerResolveOut(
        domain=domain, partner=PartnerOut.from_orm_with_logo(partner) if partner else None
    )


@router.get("/{slug}", response_model=PartnerDetailOut)
async def get_partner(slug: str, service: PartnerService = Depends(get_partner_service)):
    partner, rows = await service.detail(slug)
    return PartnerDetailOut.from_orm_with_logo(
        partner, items=[PartnerItemOut.from_row(row) for row in rows]
    )


@router.get("/{slug}/csv")
async def export_partner_csv(
    slug: str,
    current_user: User = Depends(get_current_user),
    service: PartnerService = Depends(get_partner_service),
):
    partner, rows = await service.detail(slug)
    return csv_download(exports.partner_links_csv(rows), partner.slug)


@router.get("/{slug}/report", response_model=PartnerReportOut)
async def get_partner_report(
    slug: str,
    weeks: int = Query(default=12, ge=1, le=MAX_WEEKS),
    current_user: User = Depends(get_current_user),
    service: PartnerReportService = Depends(get_partner_report_service),
):
    return await service.build(slug, weeks)


@router.get("/{slug}/report/xlsx")
async def export_partner_report(
    slug: str,
    weeks: int = Query(default=12, ge=1, le=MAX_WEEKS),
    current_user: User = Depends(get_current_user),
    service: PartnerReportService = Depends(get_partner_report_service),
):
    report = await service.build(slug, weeks)
    filename = f"{report.slug}_report_{report.generated_at:%Y-%m-%d}.xlsx"
    return file_download(exports.partner_report_xlsx(report), filename)


@router.put("/{partner_id}", response_model=PartnerOut)
async def update_partner(
    partner_id: int,
    body: PartnerUpdate,
    current_user: User = Depends(get_current_staff_user),
    service: PartnerService = Depends(get_partner_service),
):
    partner = await service.update(partner_id, body.model_dump())
    return PartnerOut.from_orm_with_logo(partner)


@router.delete("/{partner_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_partner(
    partner_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: PartnerService = Depends(get_partner_service),
):
    await service.delete(partner_id)


@router.post("/{partner_id}/links", response_model=LinkOut, status_code=status.HTTP_201_CREATED)
async def create_link(
    partner_id: int,
    body: LinkCreate,
    current_user: User = Depends(get_current_staff_user),
    service: PartnerService = Depends(get_partner_service),
):
    return await service.create_link(
        partner_id, body.item_id, body.partner_url, body.partner_article
    )


@router.post("/{partner_id}/scrape", response_model=QueuedOut, status_code=status.HTTP_202_ACCEPTED)
async def scrape_partner_links(
    partner_id: int,
    current_user: User = Depends(get_current_user),
    service: PartnerService = Depends(get_partner_service),
):
    return {"queued": await service.queue_scrape(partner_id, current_user.id)}


@router.get("/{partner_id}/domains", response_model=list[PartnerDomainOut])
async def list_partner_domains(
    partner_id: int,
    current_user: User = Depends(get_current_user),
    domains: PartnerDomainService = Depends(get_partner_domain_service),
):
    return await domains.list(partner_id)


@router.post(
    "/{partner_id}/domains", response_model=PartnerDomainOut, status_code=status.HTTP_201_CREATED
)
async def add_partner_domain(
    partner_id: int,
    body: PartnerDomainCreate,
    current_user: User = Depends(get_current_staff_user),
    domains: PartnerDomainService = Depends(get_partner_domain_service),
):
    return await domains.add(partner_id, body.domain)


@router.delete("/{partner_id}/domains/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_partner_domain(
    partner_id: int,
    domain_id: int,
    current_user: User = Depends(get_current_staff_user),
    domains: PartnerDomainService = Depends(get_partner_domain_service),
):
    await domains.remove(partner_id, domain_id)
