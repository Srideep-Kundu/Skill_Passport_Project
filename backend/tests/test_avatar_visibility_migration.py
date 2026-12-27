import importlib.util
from pathlib import Path
from unittest.mock import patch

import pytest
import sqlalchemy as sa

from alembic.migration import MigrationContext
from alembic.operations import Operations


def load_migration():
    path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0035_avatar_visibility.py"
    )

    spec = importlib.util.spec_from_file_location(
        "avatar_visibility_migration",
        path,
    )
    assert spec is not None
    assert spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


@pytest.mark.parametrize("existing_column", [False, True])
def test_avatar_migration_preserves_preferences(existing_column):
    engine = sa.create_engine("sqlite://")

    try:
        with engine.begin() as connection:
            extra = (
                ", avatar_visibility VARCHAR(24) "
                "NOT NULL DEFAULT 'private'"
                if existing_column
                else ""
            )

            connection.exec_driver_sql(
                "CREATE TABLE social_privacy_preferences ("
                "student_id VARCHAR(36) PRIMARY KEY, "
                "profile_visibility VARCHAR(24) NOT NULL, "
                "default_post_visibility VARCHAR(24) NOT NULL"
                + extra
                + ")"
            )

            connection.exec_driver_sql(
                "INSERT INTO social_privacy_preferences "
                "(student_id, profile_visibility, default_post_visibility) "
                "VALUES ('student-1', 'public', 'connections'), "
                "('student-2', 'private', 'private')"
            )

            migration = load_migration()
            operations = Operations(
                MigrationContext.configure(connection)
            )

            with patch.object(migration, "op", operations):
                migration.upgrade()
                migration.upgrade()

            rows = connection.exec_driver_sql(
                "SELECT student_id, profile_visibility, "
                "default_post_visibility, avatar_visibility "
                "FROM social_privacy_preferences ORDER BY student_id"
            ).all()

            assert rows == [
                ("student-1", "public", "connections", "private"),
                ("student-2", "private", "private", "private"),
            ]

            connection.exec_driver_sql(
                "INSERT INTO social_privacy_preferences "
                "(student_id, profile_visibility, default_post_visibility) "
                "VALUES ('student-3', 'public', 'public')"
            )

            value = connection.exec_driver_sql(
                "SELECT avatar_visibility "
                "FROM social_privacy_preferences "
                "WHERE student_id = 'student-3'"
            ).scalar_one()

            assert value == "private"

            connection.exec_driver_sql(
                "UPDATE social_privacy_preferences "
                "SET avatar_visibility = 'connections' "
                "WHERE student_id = 'student-1'"
            )

            with patch.object(migration, "op", operations):
                migration.upgrade()

            value = connection.exec_driver_sql(
                "SELECT avatar_visibility "
                "FROM social_privacy_preferences "
                "WHERE student_id = 'student-1'"
            ).scalar_one()

            assert value == "connections"

    finally:
        engine.dispose()


def test_avatar_migration_rejects_missing_table():
    engine = sa.create_engine("sqlite://")

    try:
        with engine.begin() as connection:
            migration = load_migration()

            operations = Operations(
                MigrationContext.configure(connection)
            )

            with (
                patch.object(migration, "op", operations),
                pytest.raises(RuntimeError, match="table is missing"),
            ):
                migration.upgrade()
    finally:
        engine.dispose()


def test_avatar_migration_disallows_automatic_downgrade():
    migration = load_migration()

    with pytest.raises(
        RuntimeError,
        match="Automatic downgrade is disabled",
    ):
        migration.downgrade()
