"""align indexes and constraints with the models

Revision ID: k6f7a8b9c0d1
Revises: j5e6f7a8b9c0
Create Date: 2026-11-26 12:00:00

Databases built by create_all and databases built by migrations ended up with different indexes,
so every statement here is idempotent.
"""

from alembic import op

revision = "k6f7a8b9c0d1"
down_revision = "j5e6f7a8b9c0"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE blocked_ip DROP CONSTRAINT IF EXISTS blocked_ip_ip_address_key")
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ix_blocked_ip_ip_address ON blocked_ip (ip_address)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_webhooks_webhook_user_id ON webhooks_webhook (user_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_audit_log_entry_created_at "
        "ON audit_log_entry (created_at DESC)"
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_log_entry_action ON audit_log_entry (action)")


def downgrade():
    pass
