"""availability change waits for confirmation

Revision ID: n9c0d1e2f3a4
Revises: m8b9c0d1e2f3
Create Date: 2026-11-28 15:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "n9c0d1e2f3a4"
down_revision = "m8b9c0d1e2f3"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "items_itempartnerlink", sa.Column("pending_available", sa.Boolean(), nullable=True)
    )
    op.add_column(
        "items_itempartnerlink",
        sa.Column("pending_available_count", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade():
    op.drop_column("items_itempartnerlink", "pending_available_count")
    op.drop_column("items_itempartnerlink", "pending_available")
