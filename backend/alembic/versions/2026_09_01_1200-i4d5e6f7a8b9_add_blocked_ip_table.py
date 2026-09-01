"""add blocked_ip table

Revision ID: i4d5e6f7a8b9
Revises: h3c4d5e6f7a8
Create Date: 2026-09-01 12:00:00

"""

from alembic import op
import sqlalchemy as sa


revision = "i4d5e6f7a8b9"
down_revision = "h3c4d5e6f7a8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "blocked_ip",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ip_address", sa.String(64), nullable=False, unique=True),
        sa.Column("reason", sa.String(300), nullable=True),
        sa.Column(
            "blocked_by_id",
            sa.Integer(),
            sa.ForeignKey("users_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_blocked_ip_id", "blocked_ip", ["id"])
    op.create_index("ix_blocked_ip_ip_address", "blocked_ip", ["ip_address"], unique=True)
    op.create_index("ix_blocked_ip_blocked_by_id", "blocked_ip", ["blocked_by_id"])


def downgrade():
    op.drop_index("ix_blocked_ip_blocked_by_id")
    op.drop_index("ix_blocked_ip_ip_address")
    op.drop_index("ix_blocked_ip_id")
    op.drop_table("blocked_ip")
