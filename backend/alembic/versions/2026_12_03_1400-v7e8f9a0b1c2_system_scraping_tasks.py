"""scraping tasks recorded by the system have no author

Revision ID: v7e8f9a0b1c2
Revises: u6d7e8f9a0b1
Create Date: 2026-12-03 14:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "v7e8f9a0b1c2"
down_revision = "u6d7e8f9a0b1"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("items_scrapingtask", "created_by_id", existing_type=sa.Integer(), nullable=True)


def downgrade():
    op.execute("DELETE FROM items_scrapingtask WHERE created_by_id IS NULL")
    op.alter_column("items_scrapingtask", "created_by_id", existing_type=sa.Integer(), nullable=False)
