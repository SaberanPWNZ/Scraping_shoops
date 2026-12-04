"""personal telegram subscriptions to items and partners

Revision ID: a2d3e4f5a6b7
Revises: z1c2d3e4f5a6
Create Date: 2026-12-05 10:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "a2d3e4f5a6b7"
down_revision = "z1c2d3e4f5a6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "notification_subscriptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users_user.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "item_id",
            sa.Integer(),
            sa.ForeignKey("items_item.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "partner_id",
            sa.Integer(),
            sa.ForeignKey("checker_partner.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("only_rrp", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(item_id IS NULL) <> (partner_id IS NULL)", name="ck_subscription_one_target"
        ),
    )
    op.create_index(
        "uq_subscription_user_item",
        "notification_subscriptions",
        ["user_id", "item_id"],
        unique=True,
        postgresql_where=sa.text("item_id IS NOT NULL"),
    )
    op.create_index(
        "uq_subscription_user_partner",
        "notification_subscriptions",
        ["user_id", "partner_id"],
        unique=True,
        postgresql_where=sa.text("partner_id IS NOT NULL"),
    )
    op.create_index("idx_subscription_item", "notification_subscriptions", ["item_id"])
    op.create_index("idx_subscription_partner", "notification_subscriptions", ["partner_id"])


def downgrade():
    op.drop_index("idx_subscription_partner", table_name="notification_subscriptions")
    op.drop_index("idx_subscription_item", table_name="notification_subscriptions")
    op.drop_index("uq_subscription_user_partner", table_name="notification_subscriptions")
    op.drop_index("uq_subscription_user_item", table_name="notification_subscriptions")
    op.drop_table("notification_subscriptions")
