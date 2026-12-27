"""Add private-by-default avatar visibility.

Revision ID: 0035_avatar_visibility
Revises: 0034_faculty_video_storage
"""

import sqlalchemy as sa

from alembic import op

revision = "0035_avatar_visibility"
down_revision = "0034_faculty_video_storage"
branch_labels = None
depends_on = None

_TABLE = "social_privacy_preferences"
_COLUMN = "avatar_visibility"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table(_TABLE):
        raise RuntimeError(
            "Social privacy preferences table is missing."
        )

    columns = {
        column["name"]: column
        for column in inspector.get_columns(_TABLE)
    }

    if _COLUMN not in columns:
        op.add_column(
            _TABLE,
            sa.Column(
                _COLUMN,
                sa.String(24),
                nullable=False,
                server_default=sa.text("'private'"),
            ),
        )

    inspector = sa.inspect(bind)

    column = next(
        item
        for item in inspector.get_columns(_TABLE)
        if item["name"] == _COLUMN
    )

    if (
        not isinstance(column["type"], sa.String)
        or column["type"].length != 24
        or column["nullable"]
    ):
        raise RuntimeError(
            "Unexpected avatar_visibility column schema."
        )

    default = str(column.get("default") or "")

    if default not in {
        "'private'",
        "'private'::character varying",
        "'private'::text",
    }:
        raise RuntimeError(
            "Unexpected avatar_visibility database default."
        )


def downgrade() -> None:
    raise RuntimeError(
        "Automatic downgrade is disabled because removing "
        "avatar_visibility could discard privacy preferences."
    )
