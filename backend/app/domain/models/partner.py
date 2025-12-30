"""Partner and related models"""
from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, ForeignKey, Float, JSON, Index, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Partner(Base):
    """Partner model"""
    __tablename__ = "checker_partner"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    web_site = Column(String(200), nullable=True)
    logo = Column(String(100), nullable=True)  # Path to logo
    slug = Column(String(255), unique=True, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    partner_items = relationship("PartnerItem", back_populates="partner", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Partner(id={self.id}, name='{self.name}')>"


class PartnerItem(Base):
    """Partner item model"""
    __tablename__ = "checker_partneritem"
    
    id = Column(Integer, primary_key=True, index=True)
    partner_id = Column(Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False)
    article = Column(String(50), nullable=False, index=True)
    price = Column(Numeric(10, 2), nullable=True, index=True)
    status = Column(String(50), nullable=True)
    availability = Column(String(50), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False, index=True)
    
    # Relationships
    partner = relationship("Partner", back_populates="partner_items")
    price_history = relationship("PriceHistory", back_populates="partner_item", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<PartnerItem(id={self.id}, partner_id={self.partner_id}, article='{self.article}')>"


class PriceHistory(Base):
    """Price history model"""
    __tablename__ = "checker_pricehistory"
    
    id = Column(Integer, primary_key=True, index=True)
    partner_item_id = Column(Integer, ForeignKey("checker_partneritem.id", ondelete="CASCADE"), nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    partner_item = relationship("PartnerItem", back_populates="price_history")
    
    def __repr__(self):
        return f"<PriceHistory(id={self.id}, partner_item_id={self.partner_item_id}, price={self.price})>"


class ProductURL(Base):
    """User-provided URLs for scraping"""
    __tablename__ = "checker_producturl"
    
    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(500), nullable=False)
    partner = Column(String(50), default="unknown", nullable=False)
    user_id = Column(Integer, ForeignKey("users_user.id", ondelete="CASCADE"), nullable=True)
    is_processed = Column(Boolean, default=False, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="product_urls")
    scraped_data = relationship("ProductData", back_populates="product_url", uselist=False, cascade="all, delete-orphan")
    task_logs = relationship("TaskLog", back_populates="product_url", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<ProductURL(id={self.id}, partner='{self.partner}', url='{self.url[:50]}...')>"


class ProductData(Base):
    """Scraped product data"""
    __tablename__ = "checker_productdata"
    
    id = Column(Integer, primary_key=True, index=True)
    product_url_id = Column(Integer, ForeignKey("checker_producturl.id", ondelete="CASCADE"), unique=True, nullable=False)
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
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    product_url = relationship("ProductURL", back_populates="scraped_data")
    matches = relationship("URLMatch", back_populates="product_data", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<ProductData(id={self.id}, title='{self.title}')>"


class UserProductCatalog(Base):
    """User's internal product catalog"""
    __tablename__ = "checker_userproductcatalog"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users_user.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="product_catalogs")
    sync_schedules = relationship("SyncSchedule", back_populates="catalog", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<UserProductCatalog(id={self.id}, name='{self.name}')>"


class URLMatch(Base):
    """Matches between ProductURL and internal catalog items"""
    __tablename__ = "checker_urlmatch"
    
    id = Column(Integer, primary_key=True, index=True)
    product_data_id = Column(Integer, ForeignKey("checker_productdata.id", ondelete="CASCADE"), nullable=False)
    item_id = Column(Integer, nullable=False)
    item_name = Column(String(255), nullable=True)
    confidence_level = Column(String(10), default="low", nullable=False)  # high, medium, low, manual
    confidence_score = Column(Float, default=0.0, nullable=False)
    match_reasons = Column(JSON, default=list, nullable=True)
    is_confirmed = Column(Boolean, default=False, nullable=False)
    confirmed_by_id = Column(Integer, ForeignKey("users_user.id", ondelete="SET NULL"), nullable=True)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    product_data = relationship("ProductData", back_populates="matches")
    confirmed_by_user = relationship("User", foreign_keys=[confirmed_by_id], back_populates="confirmed_matches")
    
    def __repr__(self):
        return f"<URLMatch(id={self.id}, product_data_id={self.product_data_id}, item_id={self.item_id})>"


class TaskLog(Base):
    """Logs for background tasks"""
    __tablename__ = "checker_tasklog"
    
    id = Column(Integer, primary_key=True, index=True)
    product_url_id = Column(Integer, ForeignKey("checker_producturl.id", ondelete="CASCADE"), nullable=False)
    task_type = Column(String(20), nullable=False)  # scrape, match, sync, update
    status = Column(String(20), default="pending", nullable=False)  # pending, processing, completed, failed
    celery_task_id = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    result = Column(JSON, default=dict, nullable=True)
    
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    product_url = relationship("ProductURL", back_populates="task_logs")
    
    def __repr__(self):
        return f"<TaskLog(id={self.id}, task_type='{self.task_type}', status='{self.status}')>"


class SyncSchedule(Base):
    __tablename__ = "checker_syncschedule"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users_user.id", ondelete="CASCADE"), nullable=False)
    catalog_id = Column(Integer, ForeignKey("checker_userproductcatalog.id", ondelete="CASCADE"), nullable=False)
    frequency = Column(String(20), default="daily", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_synced = Column(DateTime(timezone=True), nullable=True)
    next_sync = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    user = relationship("User", back_populates="sync_schedules")
    catalog = relationship("UserProductCatalog", back_populates="sync_schedules")
    
    __table_args__ = (
        Index("idx_user_catalog", "user_id", "catalog_id", unique=True),
    )
    
    def __repr__(self):
        return f"<SyncSchedule(id={self.id}, user_id={self.user_id}, catalog_id={self.catalog_id})>"


class ArticleMapping(Base):
    __tablename__ = "checker_articlemapping"
    
    id = Column(Integer, primary_key=True, index=True)
    partner_id = Column(Integer, ForeignKey("checker_partner.id", ondelete="CASCADE"), nullable=False)
    partner_article = Column(String(100), nullable=False, index=True)
    internal_article = Column(String(100), nullable=False, index=True)
    brand = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    partner = relationship("Partner")
    
    __table_args__ = (
        Index("idx_partner_article_mapping", "partner_id", "partner_article", unique=True),
    )
    
    def __repr__(self):
        return f"<ArticleMapping(partner_id={self.partner_id}, partner='{self.partner_article}', internal='{self.internal_article}')>"
