"""Tables kept only so deleting a partner or a tracked URL cascades into them as before.

Nothing reads or writes them. PartnerItem/PriceHistory duplicated ItemPrice/ItemPriceHistory;
ArticleMapping and TaskLog were never used. The tables still hold data in production.
TODO: drop these tables with a migration once checker_pricehistory has been checked for history
that items_itempricehistory lacks, then delete this module and the relationships to it.
"""

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class PartnerItem(Base):
    __tablename__ = "checker_partneritem"

    id = Column(Integer, primary_key=True, index=True)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False
    )
    article = Column(String(50), nullable=False, index=True)
    price = Column(Numeric(10, 2), nullable=True, index=True)
    status = Column(String(50), nullable=True)
    availability = Column(String(50), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    last_updated = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        index=True,
    )

    partner = relationship("Partner", back_populates="partner_items")
    price_history = relationship(
        "PriceHistory", back_populates="partner_item", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return (
            f"<PartnerItem(id={self.id}, partner_id={self.partner_id}, article='{self.article}')>"
        )


class PriceHistory(Base):
    __tablename__ = "checker_pricehistory"

    id = Column(Integer, primary_key=True, index=True)
    partner_item_id = Column(
        Integer,
        ForeignKey("checker_partneritem.id", ondelete="CASCADE"),
        nullable=False,
    )
    price = Column(Numeric(10, 2), nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    partner_item = relationship("PartnerItem", back_populates="price_history")

    def __repr__(self):
        return f"<PriceHistory(id={self.id}, partner_item_id={self.partner_item_id}, price={self.price})>"  # noqa: E501


class TaskLog(Base):
    __tablename__ = "checker_tasklog"

    id = Column(Integer, primary_key=True, index=True)
    product_url_id = Column(
        Integer, ForeignKey("checker_producturl.id", ondelete="CASCADE"), nullable=False
    )
    task_type = Column(String(20), nullable=False)  # scrape, match, sync, update
    status = Column(
        String(20), default="pending", nullable=False
    )  # pending, processing, completed, failed
    celery_task_id = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    result = Column(JSON, default=dict, nullable=True)

    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    product_url = relationship("ProductURL", back_populates="task_logs")

    def __repr__(self):
        return f"<TaskLog(id={self.id}, task_type='{self.task_type}', status='{self.status}')>"


class ArticleMapping(Base):
    __tablename__ = "checker_articlemapping"

    id = Column(Integer, primary_key=True, index=True)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False
    )
    partner_article = Column(String(100), nullable=False, index=True)
    internal_article = Column(String(100), nullable=False, index=True)
    brand = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    partner = relationship("Partner")

    __table_args__ = (
        Index("idx_partner_article_mapping", "partner_id", "partner_article", unique=True),
    )

    def __repr__(self):
        return f"<ArticleMapping(partner_id={self.partner_id}, partner='{self.partner_article}', internal='{self.internal_article}')>"  # noqa: E501
