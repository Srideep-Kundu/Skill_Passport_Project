"""Add institution_id and department tenant-scoping columns to students and academicians.

Revision ID: 0033_institution_tenant_ids
Revises: 0032_recruiter_profile_fields
"""

import sqlalchemy as sa

from alembic import op

revision = "0033_institution_tenant_ids"
down_revision = "0032_recruiter_profile_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "students" in tables:
        student_cols = {c["name"] for c in inspector.get_columns("students")}
        if "department" not in student_cols:
            op.add_column("students", sa.Column("department", sa.String(120), nullable=True))
        if "institution_id" not in student_cols:
            op.add_column(
                "students",
                sa.Column(
                    "institution_id",
                    sa.Uuid(),
                    sa.ForeignKey("institutions.id", ondelete="SET NULL"),
                    nullable=True,
                ),
            )
            op.create_index("ix_students_institution_id", "students", ["institution_id"])

    if "academicians" in tables:
        faculty_cols = {c["name"] for c in inspector.get_columns("academicians")}
        if "institution_id" not in faculty_cols:
            op.add_column(
                "academicians",
                sa.Column(
                    "institution_id",
                    sa.Uuid(),
                    sa.ForeignKey("institutions.id", ondelete="SET NULL"),
                    nullable=True,
                ),
            )
            op.create_index("ix_academicians_institution_id", "academicians", ["institution_id"])

    # Backfill stable institution_id only when normalized institution_name maps uniquely.
    if {"institutions", "students"}.issubset(tables):
        op.execute(
            sa.text(
                """
                UPDATE students
                SET institution_id = (
                    SELECT i.id
                    FROM institutions i
                    WHERE lower(trim(i.institution_name)) = lower(trim(students.university))
                    LIMIT 1
                )
                WHERE students.institution_id IS NULL
                  AND students.university IS NOT NULL
                  AND trim(students.university) <> ''
                  AND (
                    SELECT count(*)
                    FROM institutions i
                    WHERE lower(trim(i.institution_name)) = lower(trim(students.university))
                  ) = 1
                """
            )
        )
    if {"institutions", "academicians"}.issubset(tables):
        op.execute(
            sa.text(
                """
                UPDATE academicians
                SET institution_id = (
                    SELECT i.id
                    FROM institutions i
                    WHERE lower(trim(i.institution_name)) = lower(trim(academicians.institution_name))
                    LIMIT 1
                )
                WHERE academicians.institution_id IS NULL
                  AND academicians.institution_name IS NOT NULL
                  AND trim(academicians.institution_name) <> ''
                  AND (
                    SELECT count(*)
                    FROM institutions i
                    WHERE lower(trim(i.institution_name)) = lower(trim(academicians.institution_name))
                  ) = 1
                """
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "academicians" in tables:
        faculty_cols = {c["name"] for c in inspector.get_columns("academicians")}
        if "institution_id" in faculty_cols:
            op.drop_index("ix_academicians_institution_id", table_name="academicians")
            op.drop_column("academicians", "institution_id")

    if "students" in tables:
        student_cols = {c["name"] for c in inspector.get_columns("students")}
        if "institution_id" in student_cols:
            op.drop_index("ix_students_institution_id", table_name="students")
            op.drop_column("students", "institution_id")
        if "department" in student_cols:
            op.drop_column("students", "department")
