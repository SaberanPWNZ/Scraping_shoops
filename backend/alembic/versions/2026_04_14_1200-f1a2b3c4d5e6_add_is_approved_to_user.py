"""add is_approved to user

Revision ID: f1a2b3c4d5e6
Revises: a1b2c3d4e5f6
Create Date: 2026-04-14 12:00:00

"""

from alembic import op
import sqlalchemy as sa

revision = "f1a2b3c4d5e6"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users_user",
        sa.Column("is_approved", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.execute("UPDATE users_user SET is_approved = true WHERE is_superuser = true")


def downgrade():
    op.drop_column("users_user", "is_approved")
