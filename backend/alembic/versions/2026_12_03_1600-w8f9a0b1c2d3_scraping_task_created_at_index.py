"""index scraping tasks by creation time

Revision ID: w8f9a0b1c2d3
Revises: v7e8f9a0b1c2
Create Date: 2026-12-03 16:00:00
"""

from alembic import op

revision = "w8f9a0b1c2d3"
down_revision = "v7e8f9a0b1c2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_items_scrapingtask_created_at", "items_scrapingtask", ["created_at"])


def downgrade():
    op.drop_index("ix_items_scrapingtask_created_at", table_name="items_scrapingtask")
