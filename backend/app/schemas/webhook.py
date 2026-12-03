from datetime import datetime

from pydantic import ConfigDict

from app.core.url_safety import PublicURL
from app.schemas.common import Schema


class WebhookCreate(Schema):
    url: PublicURL
    secret: str | None = None
    on_price_change: bool = True
    on_availability_change: bool = True


class WebhookUpdate(Schema):
    url: PublicURL | None = None
    secret: str | None = None
    is_active: bool | None = None
    on_price_change: bool | None = None
    on_availability_change: bool | None = None


class WebhookOut(Schema):
    id: int
    url: str
    is_active: bool
    on_price_change: bool
    on_availability_change: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
