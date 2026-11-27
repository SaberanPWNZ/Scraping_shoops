"""unique item article, ignoring case and surrounding spaces

Revision ID: l7a8b9c0d1e2
Revises: k6f7a8b9c0d1
Create Date: 2026-11-27 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "l7a8b9c0d1e2"
down_revision = "k6f7a8b9c0d1"
branch_labels = None
depends_on = None

DUPLICATES = sa.text(
    "SELECT upper(btrim(article)) AS key, string_agg(id::text, ',' ORDER BY id) AS ids "
    "FROM items_item WHERE btrim(article) <> '' "
    "GROUP BY 1 HAVING count(*) > 1 ORDER BY 1 LIMIT 50"
)


def upgrade():
    duplicates = op.get_bind().execute(DUPLICATES).all()
    if duplicates:
        listed = "; ".join(f"{key}: ids {ids}" for key, ids in duplicates)
        raise RuntimeError(
            "items_item has duplicate articles; merge or rename them before upgrading. " + listed
        )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_items_item_article_key "
        "ON items_item (upper(btrim(article))) WHERE btrim(article) <> ''"
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS ux_items_item_article_key")
