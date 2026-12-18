"""rental listing verification + farmer warn/suspend status

Revision ID: 0026
Revises: 0025

Adds verified_at to equipment_listings (FARM-01).
Adds status enum expansion for farmers: active/warned/suspended (FARM-04).
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0026"
down_revision: str = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "equipment_listings",
        sa.Column("verified_at", sa.TIMESTAMP(timezone=True), nullable=True),
    )
    # FARM-04: farmer status column is already varchar(20), no alter needed.
    # Values 'warned' and 'suspended' are enforced in application code.


def downgrade() -> None:
    op.drop_column("equipment_listings", "verified_at")
