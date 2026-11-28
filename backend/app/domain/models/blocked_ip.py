from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class BlockedIP(Base):
    __tablename__ = "blocked_ip"

    id = Column(Integer, primary_key=True, index=True)
    ip_address = Column(String(64), nullable=False, unique=True, index=True)
    reason = Column(String(300), nullable=True)
    blocked_by_id = Column(
        Integer,
        ForeignKey("users_user.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    blocked_by = relationship("User")
