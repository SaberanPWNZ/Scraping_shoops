"""remember how each link was last parsed

Revision ID: m8b9c0d1e2f3
Revises: l7a8b9c0d1e2
Create Date: 2026-11-28 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "m8b9c0d1e2f3"
down_revision = "l7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "items_itempartnerlink", sa.Column("last_extractor", sa.String(40), nullable=True)
    )
    op.add_column(
        "items_itempartnerlink", sa.Column("last_availability", sa.String(20), nullable=True)
    )


def downgrade():
    op.drop_column("items_itempartnerlink", "last_availability")
    op.drop_column("items_itempartnerlink", "last_extractor")
