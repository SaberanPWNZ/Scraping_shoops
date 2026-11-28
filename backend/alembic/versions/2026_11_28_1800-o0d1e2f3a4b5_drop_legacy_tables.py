"""drop the unused checker_* tables left from the first data model

Revision ID: o0d1e2f3a4b5
Revises: n9c0d1e2f3a4
Create Date: 2026-11-28 18:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "o0d1e2f3a4b5"
down_revision = "n9c0d1e2f3a4"
branch_labels = None
depends_on = None

# Children first: checker_pricehistory references checker_partneritem.
_TABLES = ("checker_pricehistory", "checker_partneritem", "checker_tasklog", "checker_articlemapping")


def upgrade():
    for table in _TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table}")


def _timestamps(*names):
    return [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in names
    ]


def downgrade():
    op.create_table(
        "checker_partneritem",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "partner_id",
            sa.Integer(),
            sa.ForeignKey("checker_partner.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("article", sa.String(50), nullable=False),
        sa.Column("price", sa.Numeric(10, 2)),
        sa.Column("status", sa.String(50)),
        sa.Column("availability", sa.String(50)),
        *_timestamps("created_at", "updated_at", "last_updated"),
    )
    for column in ("id", "article", "last_updated", "price"):
        op.create_index(f"ix_checker_partneritem_{column}", "checker_partneritem", [column])

    op.create_table(
        "checker_pricehistory",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "partner_item_id",
            sa.Integer(),
            sa.ForeignKey("checker_partneritem.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        *_timestamps("timestamp"),
    )
    op.create_index("ix_checker_pricehistory_id", "checker_pricehistory", ["id"])

    op.create_table(
        "checker_tasklog",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "product_url_id",
            sa.Integer(),
            sa.ForeignKey("checker_producturl.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("task_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("celery_task_id", sa.String(100)),
        sa.Column("error_message", sa.Text()),
        sa.Column("result", sa.JSON()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        *_timestamps("created_at"),
    )
    op.create_index("ix_checker_tasklog_id", "checker_tasklog", ["id"])

    op.create_table(
        "checker_articlemapping",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "partner_id",
            sa.Integer(),
            sa.ForeignKey("checker_partner.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("partner_article", sa.String(100), nullable=False),
        sa.Column("internal_article", sa.String(100), nullable=False),
        sa.Column("brand", sa.String(100)),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        *_timestamps("created_at", "updated_at"),
    )
    for column in ("id", "internal_article", "partner_article"):
        op.create_index(f"ix_checker_articlemapping_{column}", "checker_articlemapping", [column])
    op.create_index(
        "idx_partner_article_mapping",
        "checker_articlemapping",
        ["partner_id", "partner_article"],
        unique=True,
    )
