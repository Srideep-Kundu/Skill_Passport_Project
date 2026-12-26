"""Add profile_picture_url to students.

Revision ID: 0030_student_profile_picture
Revises: 0029_github_oauth_identity
"""

import sqlalchemy as sa

from alembic import op

revision = "0030_student_profile_picture"
down_revision = "0029_github_oauth_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "students" not in set(inspector.get_table_names()):
        return
    columns = {c["name"] for c in inspector.get_columns("students")}
    if "profile_picture_url" not in columns:
        op.add_column(
            "students",
            sa.Column("profile_picture_url", sa.String(512), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "students" not in set(inspector.get_table_names()):
        return
    columns = {c["name"] for c in inspector.get_columns("students")}
    if "profile_picture_url" in columns:
        op.drop_column("students", "profile_picture_url")
