import importlib.util
import os
from pathlib import Path
from unittest.mock import patch

import pytest
import sqlalchemy as sa

from alembic.migration import MigrationContext
from alembic.operations import Operations

DATABASE_URL = os.environ.get("LSA026_TEST_POSTGRES_URL")

pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="Isolated PostgreSQL test database required",
)


def load_migration():
    path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0035_avatar_visibility.py"
    )

    spec = importlib.util.spec_from_file_location(
        "avatar_visibility_postgres_migration",
        path,
    )

    assert spec is not None
    assert spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


@pytest.mark.parametrize("existing_column", [False, True])
def test_postgresql_avatar_migration(existing_column):
    assert DATABASE_URL is not None

    url = sa.make_url(DATABASE_URL)

    assert url.database == "lsa026_avatar_review"
    assert url.host == "lsa026-avatar-postgres"

    engine = sa.create_engine(DATABASE_URL)

    try:
        with engine.connect() as connection:
            transaction = connection.begin()

            try:
                connection.exec_driver_sql(
                    "CREATE SCHEMA avatar_migration_review"
                )

                connection.exec_driver_sql(
                    "SET LOCAL search_path TO avatar_migration_review"
                )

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
                    "FROM social_privacy_preferences "
                    "ORDER BY student_id"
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

                print(
                    "PASS: PostgreSQL migration preserves preferences"
                )

            finally:
                transaction.rollback()

    finally:
        engine.dispose()
