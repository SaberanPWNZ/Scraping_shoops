"""catalog sources, wholesale price and missing-from-source flag

Revision ID: r3a4b5c6d7e8
Revises: q2f3a4b5c6d7
Create Date: 2026-12-02 18:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "r3a4b5c6d7e8"
down_revision = "q2f3a4b5c6d7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "catalog_source",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("kind", sa.String(20), server_default="google_sheet", nullable=False),
        sa.Column("sheet_id", sa.String(200), nullable=False),
        sa.Column("gid", sa.String(50), server_default="", nullable=False),
        sa.Column("sheet_name", sa.String(100), server_default="", nullable=False),
        sa.Column("brand", sa.String(100), nullable=True),
        sa.Column("column_map", sa.JSON(), nullable=False),
        sa.Column("sections_as_category", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("last_import_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_result", sa.JSON(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.add_column("items_item", sa.Column("wholesale_price", sa.Numeric(10, 2), nullable=True))
    op.add_column(
        "items_item",
        sa.Column(
            "catalog_source_id",
            sa.Integer(),
            sa.ForeignKey("catalog_source.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_items_item_catalog_source_id", "items_item", ["catalog_source_id"])
    op.add_column(
        "items_item",
        sa.Column("missing_from_source_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade():
    op.drop_column("items_item", "missing_from_source_at")
    op.drop_index("ix_items_item_catalog_source_id", table_name="items_item")
    op.drop_column("items_item", "catalog_source_id")
    op.drop_column("items_item", "wholesale_price")
    op.drop_table("catalog_source")
