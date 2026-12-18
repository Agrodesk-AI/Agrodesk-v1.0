"""subsidy schemes table (KM-03)

Revision ID: 0027
Revises: 0026

Adds subsidy_schemes table for central and state subsidy KB.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "subsidy_schemes",
        sa.Column(
            "id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")
        ),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("name_local", sa.String(300)),
        sa.Column("scope", sa.String(10), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("criteria", JSONB, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("benefit_text", sa.Text, nullable=False),
        sa.Column("source_url", sa.String(500)),
        sa.Column("source_name", sa.String(200), nullable=False),
        sa.Column("valid_from", sa.Date),
        sa.Column("valid_until", sa.Date),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("state_id", sa.Integer, sa.ForeignKey("states.id")),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_subsidy_schemes_scope", "subsidy_schemes", ["scope"])
    op.create_index("ix_subsidy_schemes_category", "subsidy_schemes", ["category"])
    op.create_index("ix_subsidy_schemes_active", "subsidy_schemes", ["is_active"])


def downgrade() -> None:
    op.drop_index("ix_subsidy_schemes_active")
    op.drop_index("ix_subsidy_schemes_category")
    op.drop_index("ix_subsidy_schemes_scope")
    op.drop_table("subsidy_schemes")
