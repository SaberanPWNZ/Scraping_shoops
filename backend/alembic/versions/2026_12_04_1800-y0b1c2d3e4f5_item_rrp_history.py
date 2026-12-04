"""remember every RRP an item had and since when

Revision ID: y0b1c2d3e4f5
Revises: x9a0b1c2d3e4
Create Date: 2026-12-04 18:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "y0b1c2d3e4f5"
down_revision = "x9a0b1c2d3e4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "items_item_rrp_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "item_id",
            sa.Integer(),
            sa.ForeignKey("items_item.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rrp_price", sa.Numeric(10, 2), nullable=True),
        sa.Column(
            "valid_from",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "idx_rrp_history_item_valid_from", "items_item_rrp_history", ["item_id", "valid_from"]
    )
    # Earlier RRPs are unknown, so today's RRP stands for the whole existing price history.
    op.execute(
        "INSERT INTO items_item_rrp_history (item_id, rrp_price, valid_from) "
        "SELECT id, rrp_price, '1970-01-01T00:00:00Z' FROM items_item WHERE rrp_price IS NOT NULL"
    )


def downgrade():
    op.drop_index("idx_rrp_history_item_valid_from", table_name="items_item_rrp_history")
    op.drop_table("items_item_rrp_history")
