from sqlalchemy import Column, DateTime, ForeignKey, Integer, LargeBinary, String, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class ScrapeSample(Base):
    __tablename__ = "scrape_sample"

    id = Column(Integer, primary_key=True)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False, index=True
    )
    link_id = Column(
        Integer, ForeignKey("items_itempartnerlink.id", ondelete="SET NULL"), nullable=True
    )
    url = Column(String(500), nullable=False)
    reason = Column(String(300), nullable=False)
    page_gz = Column(LargeBinary, nullable=False)
    page_size = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    partner = relationship("Partner")
