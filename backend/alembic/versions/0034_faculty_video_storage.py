"""Add server-controlled faculty video storage ownership.

Revision ID: 0034_faculty_video_storage
Revises: 0033_institution_tenant_ids
"""

import sqlalchemy as sa

from alembic import op

revision = "0034_faculty_video_storage"
down_revision = "0033_institution_tenant_ids"
branch_labels = None
depends_on = None

_TABLE = "faculty_videos"
_COLUMN = "storage_key"
_CONSTRAINT = "uq_faculty_videos_storage_key"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table(_TABLE):
        raise RuntimeError(
            "faculty_videos table is missing; "
            "database schema reconciliation is required."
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
                sa.String(255),
                nullable=True,
            ),
        )

    inspector = sa.inspect(bind)

    column = next(
        c for c in inspector.get_columns(_TABLE)
        if c["name"] == _COLUMN
    )

    if (
        not isinstance(column["type"], sa.String)
        or column["type"].length != 255
        or not column["nullable"]
    ):
        raise RuntimeError(
            "Unexpected faculty video storage_key schema."
        )

    unique_constraints = inspector.get_unique_constraints(
        _TABLE
    )

    has_unique_constraint = any(
        constraint["column_names"] == [_COLUMN]
        for constraint in unique_constraints
    )

    if not has_unique_constraint:
        with op.batch_alter_table(_TABLE) as batch_op:
            batch_op.create_unique_constraint(
                _CONSTRAINT,
                [_COLUMN],
            )


def downgrade() -> None:
    raise RuntimeError(
        "Automatic downgrade is disabled because removing "
        "storage_key could destroy media ownership metadata. "
        "Use a reviewed database rollback procedure."
    )