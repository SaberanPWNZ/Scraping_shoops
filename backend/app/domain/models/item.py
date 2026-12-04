from datetime import UTC, datetime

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
    event,
    func,
    inspect,
)
from sqlalchemy.orm import Session, relationship

from app.core.database import Base


def article_key(article) -> str:
    return (article or "").strip().upper()


def article_key_sql(column):
    return func.upper(func.btrim(column))


class Item(Base):
    __tablename__ = "items_item"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    original_url = Column(String(500), nullable=True)
    image_url = Column(String(500), nullable=True)
    category = Column(String(100), nullable=True)
    brand = Column(String(100), nullable=True)
    model = Column(String(100), nullable=True)
    article = Column(String(100), nullable=True, index=True)
    rrp_price = Column(Numeric(10, 2), nullable=True)
    status = Column(String(100), nullable=True)
    ean = Column(String(50), nullable=True)
    warranty = Column(String(50), nullable=True)
    device_type = Column(String(100), nullable=True)
    wholesale_price = Column(Numeric(10, 2), nullable=True)
    catalog_source_id = Column(
        Integer, ForeignKey("catalog_source.id", ondelete="SET NULL"), nullable=True, index=True
    )
    missing_from_source_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    prices = relationship("ItemPrice", back_populates="item", cascade="all, delete-orphan")
    partner_links = relationship(
        "ItemPartnerLink", back_populates="item", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index(
            "ux_items_item_article_key",
            article_key_sql(article),
            unique=True,
            postgresql_where=func.btrim(article) != "",
        ),
    )

    def __repr__(self):
        return f"<Item(id={self.id}, name='{self.name}')>"


# The first known RRP of an item also stands for every earlier moment.
RRP_KNOWN_SINCE = datetime(1970, 1, 1, tzinfo=UTC)


class ItemRrpHistory(Base):
    __tablename__ = "items_item_rrp_history"

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("items_item.id", ondelete="CASCADE"), nullable=False)
    rrp_price = Column(Numeric(10, 2), nullable=True)
    valid_from = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    item = relationship("Item")

    __table_args__ = (Index("idx_rrp_history_item_valid_from", "item_id", "valid_from"),)


def _rrp_changed(item: "Item") -> bool:
    state = inspect(item)
    if state.pending:
        return item.rrp_price is not None
    history = state.attrs.rrp_price.history
    if not history.added:
        return False
    return not history.deleted or history.deleted[0] != history.added[0]


@event.listens_for(Session, "before_flush")
def _record_rrp_changes(session, flush_context, instances):
    for obj in (*session.new, *session.dirty):
        if isinstance(obj, Item) and _rrp_changed(obj):
            record = ItemRrpHistory(item=obj, rrp_price=obj.rrp_price)
            if inspect(obj).pending:
                record.valid_from = RRP_KNOWN_SINCE
            session.add(record)


class ItemPrice(Base):
    __tablename__ = "items_itemprice"

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("items_item.id", ondelete="CASCADE"), nullable=False)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False
    )
    price = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="UAH", nullable=False)
    is_available = Column(Boolean, default=True, nullable=False)
    last_checked = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    item = relationship("Item", back_populates="prices")
    partner = relationship("Partner")

    __table_args__ = (Index("idx_item_partner", "item_id", "partner_id", unique=True),)

    def __repr__(self):
        return (
            f"<ItemPrice(item_id={self.item_id}, partner_id={self.partner_id}, price={self.price})>"
        )


class ItemPriceHistory(Base):
    __tablename__ = "items_itempricehistory"

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("items_item.id", ondelete="CASCADE"), nullable=False)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False
    )
    price = Column(Numeric(10, 2), nullable=False)
    is_available = Column(Boolean, default=True, nullable=False)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    item = relationship("Item")
    partner = relationship("Partner")

    __table_args__ = (
        Index("idx_iph_item_partner_recorded", "item_id", "partner_id", "recorded_at"),
        Index("idx_iph_recorded_at", "recorded_at"),
    )


class ItemPartnerLink(Base):
    __tablename__ = "items_itempartnerlink"

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("items_item.id", ondelete="CASCADE"), nullable=False)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False
    )
    partner_article = Column(String(100), nullable=True)
    partner_url = Column(String(500), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    last_attempt_at = Column(DateTime(timezone=True), nullable=True)
    last_success_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String(300), nullable=True)
    consecutive_failures = Column(Integer, default=0, server_default="0", nullable=False)
    last_failure_kind = Column(String(20), nullable=True)
    last_extractor = Column(String(40), nullable=True)
    last_availability = Column(String(20), nullable=True)
    pending_available = Column(Boolean, nullable=True)
    pending_available_count = Column(Integer, default=0, server_default="0", nullable=False)
    last_change_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    item = relationship("Item", back_populates="partner_links")
    partner = relationship("Partner")

    __table_args__ = (
        Index(
            "idx_item_partner_article",
            "item_id",
            "partner_id",
            "partner_article",
            unique=True,
        ),
        Index("idx_partner_article", "partner_article"),
    )

    def __repr__(self):
        return f"<ItemPartnerLink(item_id={self.item_id}, partner_id={self.partner_id})>"


class ScrapingTask(Base):
    __tablename__ = "items_scrapingtask"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    url = Column(String(500), nullable=False)
    status = Column(
        String(20), default="pending", nullable=False
    )  # pending, running, completed, failed, skipped, reset
    created_by_id = Column(Integer, ForeignKey("users_user.id", ondelete="CASCADE"), nullable=True)
    items_found = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    details_json = Column(JSON, nullable=True)

    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    completed_at = Column(DateTime(timezone=True), nullable=True)

    created_by_user = relationship("User", back_populates="scraping_tasks")

    def __repr__(self):
        return f"<ScrapingTask(id={self.id}, name='{self.name}', status='{self.status}')>"
