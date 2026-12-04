from datetime import datetime

from pydantic import model_validator

from app.schemas.common import Schema


class SubscriptionIn(Schema):
    item_id: int | None = None
    partner_id: int | None = None
    only_rrp: bool = False

    @model_validator(mode="after")
    def one_target(self):
        if (self.item_id is None) == (self.partner_id is None):
            raise ValueError("Вкажіть або товар, або партнера")
        return self


class SubscriptionOut(Schema):
    id: int
    item_id: int | None
    item_name: str | None
    partner_id: int | None
    partner_name: str | None
    partner_slug: str | None
    only_rrp: bool
    created_at: datetime
