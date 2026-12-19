"""Permit queued WhatsApp photos in the existing outbox."""

from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def _set_kind_check(kinds: str) -> None:
    op.drop_constraint("outbox_kind_check", "outbox", type_="check")
    op.create_check_constraint("outbox_kind_check", "outbox", f"kind IN ({kinds})")


def upgrade() -> None:
    _set_kind_check("'wa_session', 'wa_template', 'wa_image'")


def downgrade() -> None:
    op.execute("SET LOCAL app.is_platform_admin = 'true'")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM outbox WHERE kind = 'wa_image') THEN
                RAISE EXCEPTION 'Cannot downgrade while WhatsApp image outbox records exist';
            END IF;
        END $$;
    """)
    _set_kind_check("'wa_session', 'wa_template'")
