"""Add full_name and profile_picture_url to recruiters.

Revision ID: 0032_recruiter_profile_fields
Revises: 0031_social_networking_module
"""

import sqlalchemy as sa

from alembic import op

revision = "0032_recruiter_profile_fields"
down_revision = "0031_social_networking_module"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "recruiters" not in set(inspector.get_table_names()):
        return
    columns = {c["name"] for c in inspector.get_columns("recruiters")}
    if "full_name" not in columns:
        op.add_column(
            "recruiters",
            sa.Column("full_name", sa.String(200), nullable=True),
        )
    if "profile_picture_url" not in columns:
        op.add_column(
            "recruiters",
            sa.Column("profile_picture_url", sa.String(512), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "recruiters" not in set(inspector.get_table_names()):
        return
    columns = {c["name"] for c in inspector.get_columns("recruiters")}
    if "profile_picture_url" in columns:
        op.drop_column("recruiters", "profile_picture_url")
    if "full_name" in columns:
        op.drop_column("recruiters", "full_name")
