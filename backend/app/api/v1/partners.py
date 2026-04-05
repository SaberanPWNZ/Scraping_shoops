from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domain.models.partner import Partner

router = APIRouter()


class PartnerOut(BaseModel):
    id: int
    name: str
    slug: str
    web_site: Optional[str] = None
    is_active: bool

    class Config:
        from_attributes = True


@router.get("/", response_model=List[PartnerOut])
async def list_partners(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Partner).where(Partner.is_active == True).order_by(Partner.name)
    )
    return list(result.scalars().all())
