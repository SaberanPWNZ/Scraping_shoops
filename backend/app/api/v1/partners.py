import re
import csv
import io
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.url_safety import PublicURL
from app.core.dependencies import get_current_staff_user, get_current_user
from app.domain.models.item import Item, ItemPartnerLink, ItemPrice, ScrapingTask
from app.domain.models.partner import Partner
from app.domain.models.user import User
from app.services.link_health import link_health_fields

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
            import re as _re

            m = _re.search(r"https?://([^/]+)", partner.web_site)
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

    class Config:
        from_attributes = True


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

    class Config:
        from_attributes = True


def _slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_-]+", "-", slug)
    return slug


@router.get("/", response_model=List[PartnerOut])
async def list_partners(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Partner).order_by(Partner.name))
    return [PartnerOut.from_orm_with_logo(p) for p in result.scalars().all()]


@router.post("/", response_model=PartnerOut, status_code=status.HTTP_201_CREATED)
async def create_partner(
    body: PartnerCreate,
    current_user: User = Depends(get_current_staff_user),
    db: AsyncSession = Depends(get_db),
):
    slug = _slugify(body.name)
    existing = await db.execute(select(Partner).where(Partner.slug == slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Partner with this name already exists")
    partner = Partner(name=body.name, web_site=body.web_site, slug=slug)
    db.add(partner)
    await db.commit()
    await db.refresh(partner)
    return PartnerOut.from_orm_with_logo(partner)


@router.delete("/links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_link(
    link_id: int,
    current_user: User = Depends(get_current_staff_user),
    db: AsyncSession = Depends(get_db),
):
    link = await db.get(ItemPartnerLink, link_id)
    if not link:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Link not found")
    price_result = await db.execute(
        select(ItemPrice).where(
            ItemPrice.item_id == link.item_id,
            ItemPrice.partner_id == link.partner_id,
        )
    )
    price = price_result.scalar_one_or_none()
    if price:
        await db.delete(price)
    await db.delete(link)
    await db.commit()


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
    db: AsyncSession = Depends(get_db),
):
    stale_before = datetime.now(timezone.utc) - timedelta(hours=settings.LINK_STALE_HOURS)
    result = await db.execute(
        select(ItemPartnerLink, Item, Partner)
        .join(Item, Item.id == ItemPartnerLink.item_id)
        .join(Partner, Partner.id == ItemPartnerLink.partner_id)
        .where(
            ItemPartnerLink.is_active.is_(True),
            ItemPartnerLink.last_attempt_at.isnot(None),
            or_(
                ItemPartnerLink.consecutive_failures > 0,
                ItemPartnerLink.last_success_at.is_(None),
                ItemPartnerLink.last_success_at < stale_before,
            ),
        )
        .order_by(
            ItemPartnerLink.consecutive_failures.desc(),
            ItemPartnerLink.last_success_at.asc().nulls_first(),
        )
    )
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
        for link, item, partner in result.all()
    ]


@router.put("/links/{link_id}", response_model=LinkOut)
async def update_link(
    link_id: int,
    body: LinkUpdate,
    current_user: User = Depends(get_current_staff_user),
    db: AsyncSession = Depends(get_db),
):
    link = await db.get(ItemPartnerLink, link_id)
    if not link:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Link not found")
    url_changed = body.partner_url is not None and body.partner_url != link.partner_url
    if body.partner_url is not None:
        link.partner_url = body.partner_url
    if body.partner_article is not None:
        link.partner_article = body.partner_article
    await db.commit()
    await db.refresh(link)

    if url_changed and link.is_active:
        from app.tasks.worker import scrape_item_link

        scrape_item_link.delay(link.id)

    return link


@router.get("/{slug}", response_model=PartnerDetailOut)
async def get_partner(slug: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Partner).where(Partner.slug == slug))
    partner = result.scalar_one_or_none()
    if not partner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Partner not found")

    links_result = await db.execute(
        select(ItemPartnerLink)
        .where(
            ItemPartnerLink.partner_id == partner.id,
            ItemPartnerLink.is_active.is_(True),
        )
        .order_by(ItemPartnerLink.created_at.desc())
    )
    links = links_result.scalars().all()

    items_out = []
    for link in links:
        item = await db.get(Item, link.item_id)
        if not item:
            continue

        ip_result = await db.execute(
            select(ItemPrice).where(
                ItemPrice.item_id == link.item_id,
                ItemPrice.partner_id == partner.id,
            )
        )
        item_price = ip_result.scalar_one_or_none()

        price = float(item_price.price) if item_price and item_price.price is not None else None
        availability = None
        if item_price:
            availability = "in_stock" if item_price.is_available else "out_of_stock"

        items_out.append(
            PartnerItemOut(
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
        )

    return PartnerDetailOut(
        id=partner.id,
        name=partner.name,
        slug=partner.slug,
        web_site=partner.web_site,
        is_active=partner.is_active,
        items=items_out,
    )


@router.get("/{slug}/csv")
async def export_partner_csv(
    slug: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Partner).where(Partner.slug == slug))
    partner = result.scalar_one_or_none()
    if not partner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Partner not found")

    links_result = await db.execute(
        select(ItemPartnerLink).where(
            ItemPartnerLink.partner_id == partner.id,
            ItemPartnerLink.is_active.is_(True),
        )
    )
    links = links_result.scalars().all()

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        [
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
    )

    for link in links:
        item = await db.get(Item, link.item_id)
        if not item:
            continue
        ip_result = await db.execute(
            select(ItemPrice).where(
                ItemPrice.item_id == link.item_id,
                ItemPrice.partner_id == partner.id,
            )
        )
        ip = ip_result.scalar_one_or_none()
        price = float(ip.price) if ip and ip.price else None
        rrp = float(item.rrp_price) if item.rrp_price else None
        diff = round(price - rrp, 2) if price is not None and rrp is not None else None
        avail = "Так" if ip and ip.is_available else "Ні"
        writer.writerow(
            [
                item.article or "",
                item.name,
                item.brand or "",
                item.ean or "",
                rrp or "",
                price or "",
                diff if diff is not None else "",
                avail,
                link.partner_url,
            ]
        )

    buf.seek(0)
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
    db: AsyncSession = Depends(get_db),
):
    partner = await db.get(Partner, partner_id)
    if not partner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Partner not found")
    if body.name is not None:
        partner.name = body.name
        partner.slug = _slugify(body.name)
    if body.web_site is not None:
        partner.web_site = body.web_site
    if body.is_active is not None:
        partner.is_active = body.is_active
    if body.logo_url is not None:
        partner.logo = body.logo_url[:500] if body.logo_url else None
    await db.commit()
    await db.refresh(partner)
    return PartnerOut.from_orm_with_logo(partner)


@router.delete("/{partner_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_partner(
    partner_id: int,
    current_user: User = Depends(get_current_staff_user),
    db: AsyncSession = Depends(get_db),
):
    partner = await db.get(Partner, partner_id)
    if not partner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Partner not found")
    await db.delete(partner)
    await db.commit()


@router.post("/{partner_id}/links", response_model=LinkOut, status_code=status.HTTP_201_CREATED)
async def create_link(
    partner_id: int,
    body: LinkCreate,
    current_user: User = Depends(get_current_staff_user),
    db: AsyncSession = Depends(get_db),
):
    partner = await db.get(Partner, partner_id)
    if not partner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Partner not found")
    item = await db.get(Item, body.item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found")

    existing = await db.execute(
        select(ItemPartnerLink).where(
            ItemPartnerLink.item_id == body.item_id,
            ItemPartnerLink.partner_id == partner_id,
            ItemPartnerLink.partner_url == body.partner_url,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Link already exists")

    link = ItemPartnerLink(
        item_id=body.item_id,
        partner_id=partner_id,
        partner_url=body.partner_url,
        partner_article=body.partner_article or item.article,
    )
    db.add(link)
    await db.commit()
    await db.refresh(link)

    from app.tasks.worker import scrape_item_link

    scrape_item_link.delay(link.id)

    return link


@router.post("/{partner_id}/scrape", status_code=status.HTTP_202_ACCEPTED)
async def scrape_partner_links(
    partner_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    partner = await db.get(Partner, partner_id)
    if not partner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Partner not found")
    result = await db.execute(
        select(ItemPartnerLink).where(
            ItemPartnerLink.partner_id == partner_id,
            ItemPartnerLink.is_active.is_(True),
        )
    )
    links = result.scalars().all()
    from app.tasks.worker import scrape_item_link

    for link in links:
        scrape_item_link.delay(link.id)
    task = ScrapingTask(
        name=f"Оновити ціни партнера: {partner.name}",
        url=f"partner/{partner_id}",
        status="completed",
        created_by_id=current_user.id,
        items_found=len(links),
        completed_at=datetime.now(timezone.utc),
    )
    db.add(task)
    await db.commit()
    return {"queued": len(links)}
