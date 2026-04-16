"""extend partner logo column

Revision ID: d3e7f1a2b8c9
Revises: c1fb59ff5b4e
Create Date: 2026-04-06

"""

from alembic import op
import sqlalchemy as sa

revision = "d3e7f1a2b8c9"
down_revision = "c1fb59ff5b4e"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "checker_partner",
        "logo",
        existing_type=sa.String(100),
        type_=sa.String(500),
        existing_nullable=True,
    )


def downgrade():
    op.alter_column(
        "checker_partner",
        "logo",
        existing_type=sa.String(500),
        type_=sa.String(100),
        existing_nullable=True,
    )
