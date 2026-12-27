"""Opt-in integration tests using the isolated media validator."""

import asyncio
import os
import subprocess
from pathlib import Path
from uuid import UUID

import httpx
import pytest
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.db import Base, create_matching_view, get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Academician, FacultyVideo, Role

pytestmark = pytest.mark.skipif(
    os.environ.get("LSA026_REAL_MEDIA_TEST") != "1",
    reason="Requires the isolated media validator",
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("extension", "codec", "mime"),
    [
        ("mp4", "libx264", "video/mp4"),
        ("webm", "libvpx", "video/webm"),
    ],
)
async def test_real_faculty_upload_and_retrieval(
    tmp_path: Path,
    extension: str,
    codec: str,
    mime: str,
) -> None:
    fixture = tmp_path / f"lecture.{extension}"

    await asyncio.to_thread(
        subprocess.run,
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel", "error",
            "-f", "lavfi",
            "-i", "color=c=blue:s=64x64:r=10",
            "-t", "1",
            "-an",
            "-c:v", codec,
            "-pix_fmt", "yuv420p",
            str(fixture),
        ],
        check=True,
        timeout=30,
    )

    original = fixture.read_bytes()
    assert original

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:"
    )

    factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    previous_overrides = app.dependency_overrides.copy()

    async def override_session():
        async with factory() as session:
            yield session

    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await create_matching_view(connection)

        async with factory() as session:
            faculty = Academician(
                email="media-integration@example.test",
                password_hash=hash_password("SyntheticTestPassword123"),
                full_name="Synthetic Faculty",
                institution_name="Test Institution",
                department="Computer Science",
                designation="Professor",
            )

            session.add(faculty)
            await session.commit()
            await session.refresh(faculty)

            faculty_id = faculty.id

        token = create_access_token(
            faculty_id,
            Role.academician,
        )

        headers = {
            "Authorization": f"Bearer {token}",
        }

        app.dependency_overrides[get_session] = override_session

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            upload = await client.post(
                "/academician/videos/upload",
                headers=headers,
                files={
                    "file": (
                        fixture.name,
                        original,
                        mime,
                    ),
                },
                data={
                    "title": "Synthetic integration lecture",
                    "subject": "Computer Science",
                    "duration_minutes": "1",
                },
            )

            assert upload.status_code == 201, upload.text

            payload = upload.json()
            video_id = UUID(payload["id"])

            expected_route = (
                f"/learning/faculty-videos/{video_id}/media"
            )

            assert payload["video_url"] == expected_route

            async with factory() as session:
                record = await session.get(
                    FacultyVideo,
                    video_id,
                )

                assert record is not None
                assert record.faculty_id == faculty_id
                assert record.storage_key is not None
                assert record.storage_key.endswith(
                    f".{extension}"
                )

            media = await client.get(
                expected_route,
                headers=headers,
            )

            assert media.status_code == 200
            assert media.content == original
            assert media.headers["content-type"] == mime
            assert media.headers["cache-control"] == "private, no-store"
            assert media.headers["x-content-type-options"] == "nosniff"

            print(
                f"PASS: {extension.upper()} upload, "
                "validation, persistence and retrieval"
            )

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        await engine.dispose()
