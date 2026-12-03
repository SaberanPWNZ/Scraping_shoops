import ipaddress
from datetime import datetime

from pydantic import ConfigDict, field_validator

from app.schemas.common import Schema


class BlockedIPCreate(Schema):
    ip_address: str
    reason: str | None = None
    expires_at: datetime | None = None

    @field_validator("ip_address")
    @classmethod
    def validate_ip(cls, v: str) -> str:
        try:
            ipaddress.ip_address(v)
        except ValueError as exc:
            raise ValueError("Invalid IP address") from exc
        return v


class BlockedIPOut(Schema):
    id: int
    ip_address: str
    reason: str | None = None
    blocked_by_id: int | None = None
    expires_at: datetime | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
