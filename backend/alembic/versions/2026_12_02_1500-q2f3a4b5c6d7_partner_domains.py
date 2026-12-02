"""partner domains, seeded from existing links

Revision ID: q2f3a4b5c6d7
Revises: p1e2f3a4b5c6
Create Date: 2026-12-02 15:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "q2f3a4b5c6d7"
down_revision = "p1e2f3a4b5c6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "checker_partner_domain",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "partner_id",
            sa.Integer(),
            sa.ForeignKey("checker_partner.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("domain", sa.String(255), nullable=False, unique=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_checker_partner_domain_partner_id", "checker_partner_domain", ["partner_id"]
    )
    op.execute(
        """
        INSERT INTO checker_partner_domain (partner_id, domain)
        SELECT DISTINCT ON (domain) partner_id, domain
        FROM (
            SELECT partner_id,
                   regexp_replace(
                       lower(substring(partner_url FROM '^[a-zA-Z]+://(?:[^@/]*@)?([^/:?#]+)')),
                       '^www\\.', ''
                   ) AS domain,
                   count(*) AS links
            FROM items_itempartnerlink
            GROUP BY 1, 2
        ) used
        WHERE domain IS NOT NULL AND domain <> ''
        ORDER BY domain, links DESC, partner_id
        """
    )


def downgrade():
    op.drop_index("ix_checker_partner_domain_partner_id", table_name="checker_partner_domain")
    op.drop_table("checker_partner_domain")
