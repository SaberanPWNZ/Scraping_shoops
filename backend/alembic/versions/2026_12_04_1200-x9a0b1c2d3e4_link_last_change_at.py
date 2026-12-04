"""track when a link's price or availability last changed

Revision ID: x9a0b1c2d3e4
Revises: w8f9a0b1c2d3
Create Date: 2026-12-04 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "x9a0b1c2d3e4"
down_revision = "w8f9a0b1c2d3"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "items_itempartnerlink",
        sa.Column("last_change_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Existing links count as just changed, so none slows down before it has a real history.
    op.execute("UPDATE items_itempartnerlink SET last_change_at = now()")


def downgrade():
    op.drop_column("items_itempartnerlink", "last_change_at")
