"""add audit_log_entry table

Revision ID: h3c4d5e6f7a8
Revises: g2b3c4d5e6f7
Create Date: 2026-04-23 12:00:00

"""

from alembic import op
import sqlalchemy as sa


revision = "h3c4d5e6f7a8"
down_revision = "g2b3c4d5e6f7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "audit_log_entry",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("user_email", sa.String(150), nullable=True),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("path", sa.String(500), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=True),
        sa.Column("resource_id", sa.Integer(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("query", sa.String(500), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.String(300), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_audit_log_entry_id", "audit_log_entry", ["id"])
    op.create_index("ix_audit_log_entry_user_id", "audit_log_entry", ["user_id"])
    op.create_index("ix_audit_log_entry_action", "audit_log_entry", ["action"])
    op.create_index(
        "ix_audit_log_entry_created_at",
        "audit_log_entry",
        [sa.text("created_at DESC")],
    )


def downgrade():
    op.drop_index("ix_audit_log_entry_created_at")
    op.drop_index("ix_audit_log_entry_action")
    op.drop_index("ix_audit_log_entry_user_id")
    op.drop_index("ix_audit_log_entry_id")
    op.drop_table("audit_log_entry")
