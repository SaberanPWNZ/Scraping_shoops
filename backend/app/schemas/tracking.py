from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.core.url_safety import PublicURL


class ProductDataOut(BaseModel):
    id: int
    title: str
    price: float | None = None
    rrp_price: float | None = None
    article: str | None = None
    ean: str | None = None
    availability: str | None = None
    image_url: str | None = None
    scraped_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LinkedItemOut(BaseModel):
    id: int
    name: str
    article: str | None = None


class TrackedURLOut(BaseModel):
    id: int
    url: str
    partner: str
    is_processed: bool
    scraped_data: ProductDataOut | None = None
    linked_item: LinkedItemOut | None = None
    created_at: datetime

    @classmethod
    def from_tracked(cls, tracked) -> "TrackedURLOut":
        url, data, item = tracked.url, tracked.data, tracked.item
        return cls(
            id=url.id,
            url=url.url,
            partner=url.partner,
            is_processed=url.is_processed,
            scraped_data=ProductDataOut.model_validate(data) if data else None,
            linked_item=LinkedItemOut(id=item.id, name=item.name, article=item.article)
            if item
            else None,
            created_at=url.created_at,
        )


class AddURLIn(BaseModel):
    url: PublicURL


class LinkItemIn(BaseModel):
    item_id: int
