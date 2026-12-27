"""Regression tests for faculty video storage schema migration."""

import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa

from alembic.migration import MigrationContext
from alembic.operations import Operations

MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "0034_faculty_video_storage.py"
)


def load_migration():
    spec = importlib.util.spec_from_file_location(
        "faculty_video_storage_migration",
        MIGRATION_PATH,
    )

    assert spec is not None
    assert spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


@pytest.mark.parametrize("existing_storage_key", [False, True])
def test_storage_migration_preserves_existing_records(
    existing_storage_key: bool,
) -> None:
    engine = sa.create_engine("sqlite:///:memory:")

    try:
        with engine.begin() as connection:
            metadata = sa.MetaData()

            columns = [
                sa.Column("id", sa.Integer, primary_key=True),
                sa.Column("video_url", sa.String(2048)),
            ]

            if existing_storage_key:
                columns.append(
                    sa.Column(
                        "storage_key",
                        sa.String(255),
                        nullable=True,
                        unique=True,
                    )
                )

            videos = sa.Table(
                "faculty_videos",
                metadata,
                *columns,
            )

            metadata.create_all(connection)

            connection.execute(
                videos.insert(),
                {
                    "id": 1,
                    "video_url": "https://example.test/lecture",
                },
            )

            context = MigrationContext.configure(connection)
            migration = load_migration()

            with Operations.context(context):
                migration.upgrade()
                migration.upgrade()

            inspector = sa.inspect(connection)

            storage_column = next(
                column
                for column in inspector.get_columns("faculty_videos")
                if column["name"] == "storage_key"
            )

            assert storage_column["nullable"]
            assert storage_column["type"].length == 255

            assert any(
                constraint["column_names"] == ["storage_key"]
                for constraint in inspector.get_unique_constraints(
                    "faculty_videos"
                )
            )

            rows = connection.execute(
                sa.text(
                    "SELECT id, video_url, storage_key "
                    "FROM faculty_videos"
                )
            ).all()

            assert rows == [
                (1, "https://example.test/lecture", None)
            ]

    finally:
        engine.dispose()


def test_missing_video_table_stops_migration() -> None:
    engine = sa.create_engine("sqlite:///:memory:")

    try:
        with engine.begin() as connection:
            context = MigrationContext.configure(connection)
            migration = load_migration()

            with Operations.context(context), pytest.raises(
                RuntimeError,
                match="faculty_videos table is missing",
            ):
                migration.upgrade()
    finally:
        engine.dispose()


def test_automatic_downgrade_is_disabled() -> None:
    migration = load_migration()

    with pytest.raises(
        RuntimeError,
        match="Automatic downgrade is disabled",
    ):
        migration.downgrade()