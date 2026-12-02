"""price history index covers the latest record per link

Revision ID: p1e2f3a4b5c6
Revises: o0d1e2f3a4b5
Create Date: 2026-12-02 12:00:00
"""

from alembic import op

revision = "p1e2f3a4b5c6"
down_revision = "o0d1e2f3a4b5"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "idx_iph_item_partner_recorded",
        "items_itempricehistory",
        ["item_id", "partner_id", "recorded_at"],
    )
    op.drop_index("idx_iph_item_partner", table_name="items_itempricehistory")


def downgrade():
    op.create_index("idx_iph_item_partner", "items_itempricehistory", ["item_id", "partner_id"])
    op.drop_index("idx_iph_item_partner_recorded", table_name="items_itempricehistory")
