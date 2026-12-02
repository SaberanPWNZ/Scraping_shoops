"""catalog sources imported from uploaded files

Revision ID: u6d7e8f9a0b1
Revises: t5c6d7e8f9a0
Create Date: 2026-12-03 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "u6d7e8f9a0b1"
down_revision = "t5c6d7e8f9a0"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("catalog_source", sa.Column("file_name", sa.String(255), nullable=True))


def downgrade():
    op.execute("DELETE FROM catalog_source WHERE kind = 'file'")
    op.drop_column("catalog_source", "file_name")
