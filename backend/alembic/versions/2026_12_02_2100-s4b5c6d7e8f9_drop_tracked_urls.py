"""drop the per-user tracked URL tables

Revision ID: s4b5c6d7e8f9
Revises: r3a4b5c6d7e8
Create Date: 2026-12-02 21:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "s4b5c6d7e8f9"
down_revision = "r3a4b5c6d7e8"
branch_labels = None
depends_on = None

_TABLES = ("checker_urlmatch", "checker_productdata", "checker_producturl")


def upgrade():
    for table in _TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table}")


def downgrade():
    op.create_table(
        "checker_producturl",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("partner", sa.String(length=50), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("is_processed", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_checker_producturl_id"), "checker_producturl", ["id"], unique=False)
    op.create_table(
        "checker_productdata",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("product_url_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("rrp_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("article", sa.String(length=100), nullable=True),
        sa.Column("ean", sa.String(length=50), nullable=True),
        sa.Column("warranty", sa.String(length=100), nullable=True),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("availability", sa.String(length=50), nullable=True),
        sa.Column("raw_data", sa.JSON(), nullable=True),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["product_url_id"], ["checker_producturl.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("product_url_id"),
    )
    op.create_index(
        op.f("ix_checker_productdata_article"), "checker_productdata", ["article"], unique=False
    )
    op.create_index(op.f("ix_checker_productdata_id"), "checker_productdata", ["id"], unique=False)
    op.create_table(
        "checker_urlmatch",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("product_data_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("item_name", sa.String(length=255), nullable=True),
        sa.Column("confidence_level", sa.String(length=10), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("match_reasons", sa.JSON(), nullable=True),
        sa.Column("is_confirmed", sa.Boolean(), nullable=False),
        sa.Column("confirmed_by_id", sa.Integer(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["confirmed_by_id"], ["users_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["product_data_id"], ["checker_productdata.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_checker_urlmatch_id"), "checker_urlmatch", ["id"], unique=False)
