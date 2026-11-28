from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AuditFilter:
    user_id: int | None = None
    action: str | None = None
    resource_type: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    q: str | None = None
