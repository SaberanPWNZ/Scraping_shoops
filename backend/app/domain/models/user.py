"""User model"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, func
from sqlalchemy.orm import relationship
from app.core.database import Base


class User(Base):
    """User model"""

    __tablename__ = "users_user"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    username = Column(String(100), nullable=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    user_phone = Column(String(20), nullable=True)
    telegram_id = Column(String(50), nullable=True, index=True)
    password = Column(String(100), nullable=False)

    is_active = Column(Boolean, default=False, nullable=False)
    is_approved = Column(Boolean, default=False, nullable=False)
    is_staff = Column(Boolean, default=False, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    last_login = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    product_urls = relationship("ProductURL", back_populates="user", cascade="all, delete-orphan")
    confirmed_matches = relationship(
        "URLMatch",
        foreign_keys="URLMatch.confirmed_by_id",
        back_populates="confirmed_by_user",
    )
    scraping_tasks = relationship(
        "ScrapingTask", back_populates="created_by_user", cascade="all, delete-orphan"
    )
    webhooks = relationship("Webhook", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}')>"
