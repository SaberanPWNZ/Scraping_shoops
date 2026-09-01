"""SQLAlchemy models"""

from app.domain.models.user import User
from app.domain.models.item import Item, ItemPrice, ItemPartnerLink, ScrapingTask
from app.domain.models.partner import (
    Partner,
    PartnerItem,
    PriceHistory,
    ProductURL,
    ProductData,
    URLMatch,
    TaskLog,
    ArticleMapping,
)
from app.domain.models.webhook import Webhook
from app.domain.models.audit_log import AuditLog
from app.domain.models.blocked_ip import BlockedIP

__all__ = [
    "User",
    "Item",
    "ItemPrice",
    "ItemPartnerLink",
    "ScrapingTask",
    "Partner",
    "PartnerItem",
    "PriceHistory",
    "ProductURL",
    "ProductData",
    "URLMatch",
    "TaskLog",
    "ArticleMapping",
    "Webhook",
    "AuditLog",
    "BlockedIP",
]
