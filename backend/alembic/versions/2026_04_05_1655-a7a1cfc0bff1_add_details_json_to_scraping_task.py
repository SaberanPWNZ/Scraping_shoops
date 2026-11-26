"""add_details_json_to_scraping_task

Revision ID: a7a1cfc0bff1
Revises: 0000baseline
Create Date: 2026-04-05 16:55:29.711742+00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "a7a1cfc0bff1"
down_revision: Union[str, None] = "0000baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("items_scrapingtask", sa.Column("details_json", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("items_scrapingtask", "details_json")
