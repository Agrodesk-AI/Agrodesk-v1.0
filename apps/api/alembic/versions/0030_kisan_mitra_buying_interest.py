"""Keep Kisan Mitra buying interests private until the farmer consents."""

import sqlalchemy as sa

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None

_INTEREST_STATES = ("routing", "assigned", "waitlist", "cancelled", "closed")
_LEAD_SOURCES = ("facebook", "walk_in", "referral", "oem", "other", "agrodesk_guide")


def _choices(table: str, column: str, choices: tuple[str, ...]) -> None:
    name = f"{table}_{column}_check"
    op.drop_constraint(name, table, type_="check")
    values = ", ".join(f"'{choice}'" for choice in choices)
    op.create_check_constraint(name, table, f"{column} IN ({values})")


def upgrade() -> None:
    op.add_column(
        "buying_interests",
        sa.Column("source", sa.String(20), nullable=False, server_default="agrodesk_guide"),
    )
    op.add_column("buying_interests", sa.Column("model_hint", sa.String(100)))
    op.alter_column("buying_interests", "consent_id", nullable=True)
    _choices("buying_interests", "status", (*_INTEREST_STATES, "draft"))
    _choices("leads", "source", (*_LEAD_SOURCES, "kisan_mitra"))
    op.create_check_constraint(
        "buying_interests_source_check",
        "buying_interests",
        "source IN ('agrodesk_guide', 'kisan_mitra')",
    )
    op.create_check_constraint(
        "buying_interests_consent_check",
        "buying_interests",
        "(consent_id IS NULL AND source = 'kisan_mitra' AND status IN ('draft', 'cancelled')) "
        "OR (consent_id IS NOT NULL AND status <> 'draft')",
    )


def downgrade() -> None:
    op.execute("SET LOCAL app.is_platform_admin = 'true'")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM buying_interests WHERE consent_id IS NULL) THEN
                RAISE EXCEPTION 'Cannot downgrade while private buying interests exist';
            END IF;
        END $$;
    """)
    op.execute("UPDATE leads SET source = 'agrodesk_guide' WHERE source = 'kisan_mitra'")
    _choices("leads", "source", _LEAD_SOURCES)
    _choices("buying_interests", "status", _INTEREST_STATES)
    op.drop_constraint("buying_interests_consent_check", "buying_interests", type_="check")
    op.drop_constraint("buying_interests_source_check", "buying_interests", type_="check")
    op.alter_column("buying_interests", "consent_id", nullable=False)
    op.drop_column("buying_interests", "model_hint")
    op.drop_column("buying_interests", "source")
