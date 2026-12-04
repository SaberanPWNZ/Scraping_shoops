"""shop pages saved as evidence when a price falls below RRP

Revision ID: z1c2d3e4f5a6
Revises: y0b1c2d3e4f5
Create Date: 2026-12-04 20:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "z1c2d3e4f5a6"
down_revision = "y0b1c2d3e4f5"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "price_evidence",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "item_id",
            sa.Integer(),
            sa.ForeignKey("items_item.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "partner_id",
            sa.Integer(),
            sa.ForeignKey("checker_partner.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "link_id",
            sa.Integer(),
            sa.ForeignKey("items_itempartnerlink.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("rrp_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("page_gz", sa.LargeBinary(), nullable=False),
        sa.Column("page_size", sa.Integer(), nullable=False),
        sa.Column(
            "captured_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "idx_price_evidence_partner_item",
        "price_evidence",
        ["partner_id", "item_id", "captured_at"],
    )
    op.create_index("idx_price_evidence_captured_at", "price_evidence", ["captured_at"])


def downgrade():
    op.drop_index("idx_price_evidence_captured_at", table_name="price_evidence")
    op.drop_index("idx_price_evidence_partner_item", table_name="price_evidence")
    op.drop_table("price_evidence")
