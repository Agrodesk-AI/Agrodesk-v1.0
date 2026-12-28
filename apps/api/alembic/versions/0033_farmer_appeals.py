"""Store private farmer moderation appeals and review decisions."""

import sqlalchemy as sa
from alembic.script import ScriptDirectory

from alembic import context, op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not context.is_offline_mode():
        inspector = sa.inspect(op.get_bind())
        has_cases = inspector.has_table("support_cases")
        has_events = inspector.has_table("support_case_events")
        if has_cases != has_events:
            raise RuntimeError("Incomplete support schema at revision 0032")
        if not has_cases:
            # Some databases recorded 0032 after running the original appeals migration.
            support_revision = ScriptDirectory.from_config(context.config).get_revision("0032")
            assert support_revision is not None
            support_revision.module.upgrade()
        if inspector.has_table("farmer_appeals"):
            return

    op.create_table(
        "farmer_appeals",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "farmer_id", sa.Uuid(), sa.ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("farmer_status", sa.String(20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("decision", sa.String(20)),
        sa.Column("review_note", sa.Text()),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("reviewed_at", sa.TIMESTAMP(timezone=True)),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "decision IN ('reinstate', 'uphold')", name="farmer_appeals_decision_check"
        ),
    )
    op.create_index("farmer_appeals_history_idx", "farmer_appeals", ["farmer_id", "created_at"])
    op.create_index(
        "farmer_appeals_one_pending_idx",
        "farmer_appeals",
        ["farmer_id"],
        unique=True,
        postgresql_where=sa.text("decision IS NULL"),
    )
    op.execute("ALTER TABLE farmer_appeals ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE farmer_appeals FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY farmer_appeals_admin ON farmer_appeals FOR ALL
        USING (current_setting('app.is_platform_admin', true) = 'true')
        WITH CHECK (current_setting('app.is_platform_admin', true) = 'true')
    """)
    op.execute("""
        CREATE POLICY farmer_appeals_read ON farmer_appeals FOR SELECT
        USING (farmer_id::text = current_setting('app.current_farmer', true))
    """)
    op.execute("""
        CREATE POLICY farmer_appeals_submit ON farmer_appeals FOR INSERT
        WITH CHECK (farmer_id::text = current_setting('app.current_farmer', true)
            AND decision IS NULL AND reviewed_by IS NULL AND reviewed_at IS NULL
            AND review_note IS NULL)
    """)


def downgrade() -> None:
    op.drop_table("farmer_appeals")
