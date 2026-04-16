"""make item original_url nullable

Revision ID: a1b2c3d4e5f6
Revises: d3e7f1a2b8c9
Create Date: 2026-04-06 17:05:00

"""

from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f6"
down_revision = "d3e7f1a2b8c9"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("items_item", "original_url", existing_type=sa.String(500), nullable=True)


def downgrade():
    op.execute("UPDATE items_item SET original_url = '' WHERE original_url IS NULL")
    op.alter_column("items_item", "original_url", existing_type=sa.String(500), nullable=False)
