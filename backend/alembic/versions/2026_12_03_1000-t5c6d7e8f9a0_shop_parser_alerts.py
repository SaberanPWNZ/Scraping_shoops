"""scrape samples and the kind of a link's last failure

Revision ID: t5c6d7e8f9a0
Revises: s4b5c6d7e8f9
Create Date: 2026-12-03 10:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "t5c6d7e8f9a0"
down_revision = "s4b5c6d7e8f9"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "items_itempartnerlink", sa.Column("last_failure_kind", sa.String(20), nullable=True)
    )
    op.create_table(
        "scrape_sample",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "partner_id",
            sa.Integer(),
            sa.ForeignKey("checker_partner.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "link_id",
            sa.Integer(),
            sa.ForeignKey("items_itempartnerlink.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("reason", sa.String(300), nullable=False),
        sa.Column("page_gz", sa.LargeBinary(), nullable=False),
        sa.Column("page_size", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_scrape_sample_partner_id", "scrape_sample", ["partner_id"])


def downgrade():
    op.drop_index("ix_scrape_sample_partner_id", table_name="scrape_sample")
    op.drop_table("scrape_sample")
    op.drop_column("items_itempartnerlink", "last_failure_kind")
