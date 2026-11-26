"""baseline schema before the first incremental migration

Revision ID: 0000baseline
Revises:
Create Date: 2026-11-26 12:00:00

The tables used to be created by Base.metadata.create_all at startup, so the first incremental
migrations altered tables no migration created. Existing databases are already past this
revision and never run it; it only builds a fresh database.
"""

import sqlalchemy as sa
from alembic import op

revision = "0000baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "checker_partner",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("web_site", sa.String(length=200), nullable=True),
        sa.Column("logo", sa.String(length=100), nullable=True),
        sa.Column("slug", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_checker_partner_id"), "checker_partner", ["id"], unique=False)
    op.create_index(op.f("ix_checker_partner_slug"), "checker_partner", ["slug"], unique=True)
    op.create_table(
        "items_item",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("original_url", sa.String(length=500), nullable=False),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("brand", sa.String(length=100), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("article", sa.String(length=100), nullable=True),
        sa.Column("rrp_price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("status", sa.String(length=100), nullable=True),
        sa.Column("ean", sa.String(length=50), nullable=True),
        sa.Column("warranty", sa.String(length=50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_items_item_article"), "items_item", ["article"], unique=False)
    op.create_index(op.f("ix_items_item_id"), "items_item", ["id"], unique=False)
    op.create_table(
        "users_user",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=100), nullable=False),
        sa.Column("username", sa.String(length=100), nullable=True),
        sa.Column("first_name", sa.String(length=100), nullable=True),
        sa.Column("last_name", sa.String(length=100), nullable=True),
        sa.Column("user_phone", sa.String(length=20), nullable=True),
        sa.Column("telegram_id", sa.String(length=50), nullable=True),
        sa.Column("password", sa.String(length=100), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_staff", sa.Boolean(), nullable=False),
        sa.Column("is_superuser", sa.Boolean(), nullable=False),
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
        sa.Column("last_login", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_user_email"), "users_user", ["email"], unique=True)
    op.create_index(op.f("ix_users_user_id"), "users_user", ["id"], unique=False)
    op.create_index(op.f("ix_users_user_telegram_id"), "users_user", ["telegram_id"], unique=False)
    op.create_table(
        "checker_articlemapping",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("partner_id", sa.Integer(), nullable=False),
        sa.Column("partner_article", sa.String(length=100), nullable=False),
        sa.Column("internal_article", sa.String(length=100), nullable=False),
        sa.Column("brand", sa.String(length=100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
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
        sa.ForeignKeyConstraint(["partner_id"], ["checker_partner.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_partner_article_mapping",
        "checker_articlemapping",
        ["partner_id", "partner_article"],
        unique=True,
    )
    op.create_index(
        op.f("ix_checker_articlemapping_id"), "checker_articlemapping", ["id"], unique=False
    )
    op.create_index(
        op.f("ix_checker_articlemapping_internal_article"),
        "checker_articlemapping",
        ["internal_article"],
        unique=False,
    )
    op.create_index(
        op.f("ix_checker_articlemapping_partner_article"),
        "checker_articlemapping",
        ["partner_article"],
        unique=False,
    )
    op.create_table(
        "checker_partneritem",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("partner_id", sa.Integer(), nullable=False),
        sa.Column("article", sa.String(length=50), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=True),
        sa.Column("availability", sa.String(length=50), nullable=True),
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
        sa.Column(
            "last_updated",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["partner_id"], ["checker_partner.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_checker_partneritem_article"), "checker_partneritem", ["article"], unique=False
    )
    op.create_index(op.f("ix_checker_partneritem_id"), "checker_partneritem", ["id"], unique=False)
    op.create_index(
        op.f("ix_checker_partneritem_last_updated"),
        "checker_partneritem",
        ["last_updated"],
        unique=False,
    )
    op.create_index(
        op.f("ix_checker_partneritem_price"), "checker_partneritem", ["price"], unique=False
    )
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
        "items_itempartnerlink",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("partner_id", sa.Integer(), nullable=False),
        sa.Column("partner_article", sa.String(length=100), nullable=True),
        sa.Column("partner_url", sa.String(length=500), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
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
        sa.ForeignKeyConstraint(["item_id"], ["items_item.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["partner_id"], ["checker_partner.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_item_partner_article",
        "items_itempartnerlink",
        ["item_id", "partner_id", "partner_article"],
        unique=True,
    )
    op.create_index(
        "idx_partner_article", "items_itempartnerlink", ["partner_article"], unique=False
    )
    op.create_index(
        op.f("ix_items_itempartnerlink_id"), "items_itempartnerlink", ["id"], unique=False
    )
    op.create_table(
        "items_itemprice",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("partner_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column(
            "last_checked",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["item_id"], ["items_item.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["partner_id"], ["checker_partner.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_item_partner", "items_itemprice", ["item_id", "partner_id"], unique=True)
    op.create_index(op.f("ix_items_itemprice_id"), "items_itemprice", ["id"], unique=False)
    op.create_table(
        "items_itempricehistory",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("partner_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["item_id"], ["items_item.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["partner_id"], ["checker_partner.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_iph_item_partner", "items_itempricehistory", ["item_id", "partner_id"], unique=False
    )
    op.create_index("idx_iph_recorded_at", "items_itempricehistory", ["recorded_at"], unique=False)
    op.create_index(
        op.f("ix_items_itempricehistory_id"), "items_itempricehistory", ["id"], unique=False
    )
    op.create_table(
        "items_scrapingtask",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=False),
        sa.Column("items_found", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by_id"], ["users_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_items_scrapingtask_id"), "items_scrapingtask", ["id"], unique=False)
    op.create_table(
        "checker_pricehistory",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("partner_item_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "timestamp", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["partner_item_id"], ["checker_partneritem.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_checker_pricehistory_id"), "checker_pricehistory", ["id"], unique=False
    )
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
        "checker_tasklog",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("product_url_id", sa.Integer(), nullable=False),
        sa.Column("task_type", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("celery_task_id", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["product_url_id"], ["checker_producturl.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_checker_tasklog_id"), "checker_tasklog", ["id"], unique=False)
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


def downgrade() -> None:
    op.drop_table("checker_urlmatch")
    op.drop_table("checker_tasklog")
    op.drop_table("checker_productdata")
    op.drop_table("checker_pricehistory")
    op.drop_table("items_scrapingtask")
    op.drop_table("items_itempricehistory")
    op.drop_table("items_itemprice")
    op.drop_table("items_itempartnerlink")
    op.drop_table("checker_producturl")
    op.drop_table("checker_partneritem")
    op.drop_table("checker_articlemapping")
    op.drop_table("users_user")
    op.drop_table("items_item")
    op.drop_table("checker_partner")
