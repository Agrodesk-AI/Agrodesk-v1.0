"""Add monthly Riva token counters to dealers."""

import sqlalchemy as sa

from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


_OUTCOME_CHECK = "agent_runs_outcome_check"
_OUTCOMES = ("replied", "handoff", "opted_out", "skipped", "disabled", "superseded")


def _set_outcomes(outcomes: tuple[str, ...]) -> None:
    op.drop_constraint(_OUTCOME_CHECK, "agent_runs", type_="check")
    values = ", ".join(f"'{outcome}'" for outcome in outcomes)
    op.create_check_constraint(_OUTCOME_CHECK, "agent_runs", f"outcome IN ({values})")


def upgrade() -> None:
    _set_outcomes((*_OUTCOMES, "budget_exceeded"))
    op.add_column("dealers", sa.Column("token_budget_monthly", sa.Integer()))
    op.add_column(
        "dealers",
        sa.Column("tokens_used_this_month", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("dealers", sa.Column("token_usage_month", sa.Date()))


def downgrade() -> None:
    # Agent runs force RLS, including for the table owner.
    op.execute("SET LOCAL app.is_platform_admin = 'true'")
    op.execute("UPDATE agent_runs SET outcome = 'skipped' WHERE outcome = 'budget_exceeded'")
    _set_outcomes(_OUTCOMES)
    op.drop_column("dealers", "token_usage_month")
    op.drop_column("dealers", "tokens_used_this_month")
    op.drop_column("dealers", "token_budget_monthly")
