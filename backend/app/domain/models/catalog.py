from sqlalchemy import JSON, Boolean, Column, DateTime, Integer, String, func

from app.core.database import Base


class CatalogSource(Base):
    __tablename__ = "catalog_source"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    kind = Column(String(20), nullable=False, default="google_sheet", server_default="google_sheet")
    sheet_id = Column(String(200), nullable=False)
    gid = Column(String(50), nullable=False, default="", server_default="")
    sheet_name = Column(String(100), nullable=False, default="", server_default="")
    file_name = Column(String(255), nullable=True)
    brand = Column(String(100), nullable=True)
    column_map = Column(JSON, nullable=False, default=dict)
    sections_as_category = Column(Boolean, nullable=False, default=True, server_default="true")
    is_active = Column(Boolean, nullable=False, default=True, server_default="true")
    last_import_at = Column(DateTime(timezone=True), nullable=True)
    last_result = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
