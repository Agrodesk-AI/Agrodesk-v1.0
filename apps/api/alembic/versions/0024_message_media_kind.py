"""messages.media_kind — what the customer actually sent

Revision ID: 0024
Revises: 0023

`media_url` says a message has an attachment; this says whether it is a voice note, photo,
video, document or sticker, so the inbox can label it and Mitra can ask for text instead of
handing over a blank message.
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels = None
depends_on = None

_KINDS = ("audio", "image", "video", "document", "sticker")


def upgrade() -> None:
    op.add_column("messages", sa.Column("media_kind", sa.String(20)))
    kinds = ",".join(f"'{k}'" for k in _KINDS)
    op.create_check_constraint(
        "messages_media_kind_check",
        "messages",
        f"media_kind IS NULL OR media_kind IN ({kinds})",
    )


def downgrade() -> None:
    op.drop_constraint("messages_media_kind_check", "messages", type_="check")
    op.drop_column("messages", "media_kind")
