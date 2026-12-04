from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    func,
)

from app.core.database import Base


class PriceEvidence(Base):
    __tablename__ = "price_evidence"

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("items_item.id", ondelete="CASCADE"), nullable=False)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False
    )
    link_id = Column(
        Integer, ForeignKey("items_itempartnerlink.id", ondelete="SET NULL"), nullable=True
    )
    url = Column(String(500), nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    rrp_price = Column(Numeric(10, 2), nullable=False)
    page_gz = Column(LargeBinary, nullable=False)
    page_size = Column(Integer, nullable=False)
    captured_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("idx_price_evidence_partner_item", "partner_id", "item_id", "captured_at"),
        Index("idx_price_evidence_captured_at", "captured_at"),
    )
