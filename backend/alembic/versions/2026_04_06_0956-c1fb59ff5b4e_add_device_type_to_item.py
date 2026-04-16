"""add_device_type_to_item

Revision ID: c1fb59ff5b4e
Revises: a7a1cfc0bff1
Create Date: 2026-04-06 09:56:17.975401+00:00

"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c1fb59ff5b4e"
down_revision: Union[str, None] = "a7a1cfc0bff1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("items_item", sa.Column("device_type", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("items_item", "device_type")
