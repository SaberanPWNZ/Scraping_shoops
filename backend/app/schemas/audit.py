from datetime import datetime
from typing import Any

from pydantic import ConfigDict

from app.schemas.common import Schema


class AuditLogOut(Schema):
    id: int
    user_id: int | None = None
    user_email: str | None = None
    method: str
    path: str
    status_code: int | None = None
    action: str | None = None
    resource_type: str | None = None
    resource_id: int | None = None
    payload: Any = None
    query: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
