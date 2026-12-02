from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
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


class ProductURL(Base):
    __tablename__ = "checker_producturl"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(500), nullable=False)
    partner = Column(String(50), default="unknown", nullable=False)
    user_id = Column(Integer, ForeignKey("users_user.id", ondelete="CASCADE"), nullable=True)
    is_processed = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user = relationship("User", back_populates="product_urls")
    scraped_data = relationship(
        "ProductData",
        back_populates="product_url",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<ProductURL(id={self.id}, partner='{self.partner}', url='{self.url[:50]}...')>"


class ProductData(Base):
    __tablename__ = "checker_productdata"

    id = Column(Integer, primary_key=True, index=True)
    product_url_id = Column(
        Integer,
        ForeignKey("checker_producturl.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Numeric(10, 2), nullable=True)
    rrp_price = Column(Numeric(10, 2), nullable=True)
    article = Column(String(100), nullable=True, index=True)
    ean = Column(String(50), nullable=True)
    warranty = Column(String(100), nullable=True)
    image_url = Column(String(500), nullable=True)
    availability = Column(String(50), nullable=True)
    raw_data = Column(JSON, default=dict, nullable=True)

    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    product_url = relationship("ProductURL", back_populates="scraped_data")
    matches = relationship("URLMatch", back_populates="product_data", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<ProductData(id={self.id}, title='{self.title}')>"


class URLMatch(Base):
    __tablename__ = "checker_urlmatch"

    id = Column(Integer, primary_key=True, index=True)
    product_data_id = Column(
        Integer,
        ForeignKey("checker_productdata.id", ondelete="CASCADE"),
        nullable=False,
    )
    item_id = Column(Integer, nullable=False)
    item_name = Column(String(255), nullable=True)
    confidence_level = Column(
        String(10), default="low", nullable=False
    )  # high, medium, low, manual
    confidence_score = Column(Float, default=0.0, nullable=False)
    match_reasons = Column(JSON, default=list, nullable=True)
    is_confirmed = Column(Boolean, default=False, nullable=False)
    confirmed_by_id = Column(
        Integer, ForeignKey("users_user.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    product_data = relationship("ProductData", back_populates="matches")
    confirmed_by_user = relationship(
        "User", foreign_keys=[confirmed_by_id], back_populates="confirmed_matches"
    )

    def __repr__(self):
        return f"<URLMatch(id={self.id}, product_data_id={self.product_data_id}, item_id={self.item_id})>"  # noqa: E501
