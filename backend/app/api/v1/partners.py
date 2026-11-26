import csv
import io
import re
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict

from app.api.deps import get_partner_service
from app.core.dependencies import get_current_staff_user, get_current_user
from app.core.url_safety import PublicURL
from app.domain.models.partner import Partner
from app.domain.models.user import User
from app.services.link_health import link_health_fields
from app.services.partner_service import LinkRow, PartnerService

router = APIRouter()


class PartnerOut(BaseModel):
    id: int
    name: str
    slug: str
    web_site: Optional[str] = None
    is_active: bool
    logo_url: Optional[str] = None

    @classmethod
    def from_orm_with_logo(cls, partner: "Partner") -> "PartnerOut":
        if partner.logo and partner.logo.startswith("http"):
            logo = partner.logo
        elif partner.web_site:
            m = re.search(r"https?://([^/]+)", partner.web_site)
            domain = m.group(1) if m else ""
            logo = f"https://www.google.com/s2/favicons?domain={domain}&sz=64" if domain else None
        else:
            logo = None
        return cls(
            id=partner.id,
            name=partner.name,
            slug=partner.slug,
            web_site=partner.web_site,
            is_active=partner.is_active,
            logo_url=logo,
        )

    model_config = ConfigDict(from_attributes=True)


class PartnerCreate(BaseModel):
    name: str
    web_site: Optional[str] = None


class PartnerUpdate(BaseModel):
    name: Optional[str] = None
    web_site: Optional[str] = None
    is_active: Optional[bool] = None
    logo_url: Optional[str] = None


class PartnerItemOut(BaseModel):
    id: int
    article: Optional[str] = None
    partner_url: str
    price: Optional[float] = None
    availability: Optional[str] = None
    item_id: int
    item_name: str
    item_rrp_price: Optional[float] = None
    health: Optional[str] = None
    last_attempt_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None
    consecutive_failures: int = 0


class PartnerDetailOut(BaseModel):
    id: int
    name: str
    slug: str
    web_site: Optional[str] = None
    is_active: bool
    items: List[PartnerItemOut]


class LinkCreate(BaseModel):
    item_id: int
    partner_url: PublicURL
    partner_article: Optional[str] = None


class LinkUpdate(BaseModel):
    partner_url: Optional[PublicURL] = None
    partner_article: Optional[str] = None


class LinkOut(BaseModel):
    id: int
    item_id: int
    partner_id: int
    partner_url: str
    partner_article: Optional[str] = None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


def _partner_item_out(row: LinkRow) -> PartnerItemOut:
    link, item, item_price = row
    price = None
    availability = None
    if item_price:
        price = float(item_price.price) if item_price.price is not None else None
        availability = "in_stock" if item_price.is_available else "out_of_stock"
    return PartnerItemOut(
        id=link.id,
        article=link.partner_article,
        partner_url=link.partner_url,
        price=price,
        availability=availability,
        item_id=item.id,
        item_name=item.name,
        item_rrp_price=float(item.rrp_price) if item.rrp_price else None,
        **link_health_fields(link),
    )


def _csv_row(row: LinkRow) -> list:
    link, item, ip = row
    price = float(ip.price) if ip and ip.price else None
    rrp = float(item.rrp_price) if item.rrp_price else None
    diff = round(price - rrp, 2) if price is not None and rrp is not None else None
    return [
        item.article or "",
        item.name,
        item.brand or "",
        item.ean or "",
        rrp or "",
        price or "",
        diff if diff is not None else "",
        "Так" if ip and ip.is_available else "Ні",
        link.partner_url,
    ]


_CSV_HEADER = [
    "Артикул",
    "Назва товару",
    "Бренд",
    "EAN",
    "РРЦ",
    "Ціна партнера",
    "Різниця",
    "Наявність",
    "URL",
]


@router.get("/", response_model=List[PartnerOut])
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


class LinkProblemOut(BaseModel):
    link_id: int
    item_id: int
    item_name: str
    partner_id: int
    partner_name: str
    partner_slug: str
    partner_url: str
    health: str
    last_attempt_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None
    consecutive_failures: int = 0


@router.get("/links/problems", response_model=List[LinkProblemOut])
async def list_problem_links(
    current_user: User = Depends(get_current_user),
    service: PartnerService = Depends(get_partner_service),
):
    return [
        LinkProblemOut(
            link_id=link.id,
            item_id=item.id,
            item_name=item.name,
            partner_id=partner.id,
            partner_name=partner.name,
            partner_slug=partner.slug,
            partner_url=link.partner_url,
            **link_health_fields(link),
        )
        for link, item, partner in await service.problem_links()
    ]


@router.put("/links/{link_id}", response_model=LinkOut)
async def update_link(
    link_id: int,
    body: LinkUpdate,
    current_user: User = Depends(get_current_staff_user),
    service: PartnerService = Depends(get_partner_service),
):
    return await service.update_link(link_id, body.partner_url, body.partner_article)


@router.get("/{slug}", response_model=PartnerDetailOut)
async def get_partner(slug: str, service: PartnerService = Depends(get_partner_service)):
    partner, rows = await service.detail(slug)
    return PartnerDetailOut(
        id=partner.id,
        name=partner.name,
        slug=partner.slug,
        web_site=partner.web_site,
        is_active=partner.is_active,
        items=[_partner_item_out(row) for row in rows],
    )


@router.get("/{slug}/csv")
async def export_partner_csv(
    slug: str,
    current_user: User = Depends(get_current_user),
    service: PartnerService = Depends(get_partner_service),
):
    partner, rows = await service.detail(slug)

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(_CSV_HEADER)
    writer.writerows(_csv_row(row) for row in rows)

    filename = f"{partner.slug}_{datetime.now().strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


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


@router.post("/{partner_id}/scrape", status_code=status.HTTP_202_ACCEPTED)
async def scrape_partner_links(
    partner_id: int,
    current_user: User = Depends(get_current_user),
    service: PartnerService = Depends(get_partner_service),
):
    return {"queued": await service.queue_scrape(partner_id, current_user.id)}
