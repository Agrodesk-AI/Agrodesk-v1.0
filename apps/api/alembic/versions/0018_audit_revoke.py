"""staff token revocation + append-only audit log

Revision ID: 0018
Revises: 0017

users.token_version is copied into every staff access / refresh token ("tv"); bumping it
(deactivate, role change, sign-out-everywhere) invalidates all outstanding tokens at once.
audit_log records owner-sensitive changes. Append-only: RLS has SELECT + INSERT policies
only, and the app role loses UPDATE / DELETE on the table.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels = None
depends_on = None

TENANT = "dealer_id::text = current_setting('app.current_dealer', true)"
ADMIN = "current_setting('app.is_platform_admin', true) = 'true'"


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0")
    )

    op.create_table(
        "audit_log",
        sa.Column(
            "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column("dealer_id", UUID(as_uuid=True), sa.ForeignKey("dealers.id", ondelete="CASCADE")),
        sa.Column(
            "actor_user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("actor_name", sa.String(200)),
        sa.Column("actor_role", sa.String(20)),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("entity_type", sa.String(30), nullable=False),
        sa.Column("entity_id", UUID(as_uuid=True)),
        sa.Column("entity_label", sa.String(200)),
        sa.Column("changes", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        # clock_timestamp, not now(): several rows in one transaction still order correctly
        sa.Column(
            "at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("clock_timestamp()"),
        ),
    )
    op.create_index("audit_log_dealer_at_idx", "audit_log", ["dealer_id", sa.text("at DESC")])
    op.execute("ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE audit_log FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY audit_log_read ON audit_log FOR SELECT USING ({TENANT} OR {ADMIN})")
    op.execute(
        f"CREATE POLICY audit_log_insert ON audit_log FOR INSERT WITH CHECK ({TENANT} OR {ADMIN})"
    )
    # Belt and braces next to RLS: the app role can't rewrite history even with a bad policy.
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agrodesk_app') THEN
            REVOKE UPDATE, DELETE ON audit_log FROM agrodesk_app;
          END IF;
        END $$
    """)


def downgrade() -> None:
    op.drop_table("audit_log")
    op.drop_column("users", "token_version")
