from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class Partner(Base):
    __tablename__ = "checker_partner"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    web_site = Column(String(200), nullable=True)
    logo = Column(String(500), nullable=True)
    slug = Column(String(255), unique=True, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self):
        return f"<Partner(id={self.id}, name='{self.name}')>"


class PartnerDomain(Base):
    __tablename__ = "checker_partner_domain"

    id = Column(Integer, primary_key=True)
    partner_id = Column(
        Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain = Column(String(255), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    partner = relationship("Partner")
