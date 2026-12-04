from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    func,
    text,
)

from app.core.database import Base


class Subscription(Base):
    __tablename__ = "notification_subscriptions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users_user.id", ondelete="CASCADE"), nullable=False)
    item_id = Column(Integer, ForeignKey("items_item.id", ondelete="CASCADE"), nullable=True)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=True
    )
    only_rrp = Column(Boolean, default=False, server_default=text("false"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "(item_id IS NULL) <> (partner_id IS NULL)", name="ck_subscription_one_target"
        ),
        Index(
            "uq_subscription_user_item",
            "user_id",
            "item_id",
            unique=True,
            postgresql_where=text("item_id IS NOT NULL"),
        ),
        Index(
            "uq_subscription_user_partner",
            "user_id",
            "partner_id",
            unique=True,
            postgresql_where=text("partner_id IS NOT NULL"),
        ),
        Index("idx_subscription_item", "item_id"),
        Index("idx_subscription_partner", "partner_id"),
    )
