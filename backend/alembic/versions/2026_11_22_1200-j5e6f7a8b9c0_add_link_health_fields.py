"""add scrape health fields to items_itempartnerlink

Revision ID: j5e6f7a8b9c0
Revises: i4d5e6f7a8b9
Create Date: 2026-11-22 12:00:00

"""

from alembic import op
import sqlalchemy as sa


revision = "j5e6f7a8b9c0"
down_revision = "i4d5e6f7a8b9"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "items_itempartnerlink",
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "items_itempartnerlink",
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "items_itempartnerlink",
        sa.Column("last_error", sa.String(300), nullable=True),
    )
    op.add_column(
        "items_itempartnerlink",
        sa.Column("consecutive_failures", sa.Integer(), server_default="0", nullable=False),
    )
    # Existing links already have prices, so seed success time from the last price check
    op.execute(
        """
        UPDATE items_itempartnerlink AS l
        SET last_success_at = p.last_checked, last_attempt_at = p.last_checked
        FROM items_itemprice AS p
        WHERE p.item_id = l.item_id AND p.partner_id = l.partner_id
        """
    )


def downgrade():
    op.drop_column("items_itempartnerlink", "consecutive_failures")
    op.drop_column("items_itempartnerlink", "last_error")
    op.drop_column("items_itempartnerlink", "last_success_at")
    op.drop_column("items_itempartnerlink", "last_attempt_at")
