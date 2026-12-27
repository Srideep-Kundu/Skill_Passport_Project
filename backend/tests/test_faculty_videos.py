"""Tests for Faculty Video Lectures Upload & Student Discovery by Faculty Name."""

from pathlib import Path
from uuid import UUID

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db import Base, create_matching_view, get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Academician, Role, Student
from app.models.domain import FacultyVideo


@pytest_asyncio.fixture
async def api_client():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await create_matching_view(connection)

    async def override_session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client, factory
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_faculty_video_upload_and_student_discovery(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = api_client

    # 1. Setup Faculty and Student accounts
    async with factory() as session:
        fac = Academician(
            email="dr.ananya@demo.ac.in",
            password_hash=hash_password("FacultyPass123"),
            full_name="Dr. Ananya Sharma",
            institution_name="National Institute of Technology Demo University",
            department="Computer Science Engineering",
            designation="Associate Professor",
            research_areas=["AI", "Systems"],
            years_experience=8,
            technical_skills=["Python", "FastAPI", "pgvector"],
        )
        st = Student(
            email="student.maya@demo.ac.in",
            password_hash=hash_password("StudentPass123"),
            full_name="Maya Rivera",
            university="Harbor Polytechnic University",
        )
        session.add_all([fac, st])
        await session.commit()
        await session.refresh(fac)
        await session.refresh(st)
        fac_id = fac.id
        st_id = st.id

    fac_token = create_access_token(fac_id, Role.academician)
    st_token = create_access_token(st_id, Role.student)

    # 2. Faculty uploads/publishes a video lecture
    payload = {
        "title": "Quantum Computing & Qubit Superposition Fundamentals",
        "description": "Introduction to quantum gates, superposition, and entanglement algorithms.",
        "video_url": "https://www.youtube.com/watch?v=QuAn8d2QJgE",
        "thumbnail_url": "https://example.com/thumb.jpg",
        "duration_minutes": 55,
        "subject": "Quantum Computing",
        "department": "Computer Science Engineering",
        "skills_covered": ["Quantum Computing", "Qiskit", "Linear Algebra"],
        "notes_markdown": "# Quantum Gates Cheat Sheet\n\n- Hadamard Gate: creates equal superposition.",
        "is_published": True,
    }

    create_resp = await client.post(
        "/academician/videos",
        json=payload,
        headers={"Authorization": f"Bearer {fac_token}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    video_data = create_resp.json()
    assert video_data["title"] == payload["title"]
    assert video_data["faculty_name"] == "Dr. Ananya Sharma"
    video_id = video_data["id"]

    # 3. Faculty lists own uploaded videos
    own_resp = await client.get(
        "/academician/videos",
        headers={"Authorization": f"Bearer {fac_token}"},
    )
    assert own_resp.status_code == 200
    own_videos = own_resp.json()
    assert any(v["id"] == video_id for v in own_videos)

    # 4. Student discovers faculty video masterclasses without filter
    catalog_resp = await client.get(
        "/learning/faculty-videos",
        headers={"Authorization": f"Bearer {st_token}"},
    )
    assert catalog_resp.status_code == 200
    catalog_data = catalog_resp.json()
    assert catalog_data["total"] >= 1
    assert any(v["id"] == video_id for v in catalog_data["items"])
    assert "Dr. Ananya Sharma" in catalog_data["faculty_names"]

    # 5. Student filters specifically by Faculty Name
    faculty_name = "Dr. Ananya Sharma"
    filtered_resp = await client.get(
        f"/learning/faculty-videos?faculty_name={faculty_name}",
        headers={"Authorization": f"Bearer {st_token}"},
    )
    assert filtered_resp.status_code == 200
    filtered_data = filtered_resp.json()
    assert len(filtered_data["items"]) >= 1
    for item in filtered_data["items"]:
        assert "ananya" in item["faculty_name"].lower()

    # 6. Student tracks video view
    view_resp = await client.post(
        f"/learning/faculty-videos/{video_id}/view",
        headers={"Authorization": f"Bearer {st_token}"},
    )
    assert view_resp.status_code == 200
    assert view_resp.json()["views_count"] == 1

    # 7. Faculty deletes own video
    del_resp = await client.delete(
        f"/academician/videos/{video_id}",
        headers={"Authorization": f"Bearer {fac_token}"},
    )
    assert del_resp.status_code == 204

@pytest.mark.asyncio
async def test_uploaded_video_has_server_managed_storage_key(
    accepted_video_transport,
    api_client: tuple[
        httpx.AsyncClient,
        async_sessionmaker[AsyncSession],
    ],
) -> None:
    client, factory = api_client

    async with factory() as session:
        faculty = Academician(
            email="storage-faculty@example.test",
            password_hash=hash_password("TestPassword123"),
            full_name="Storage Test Faculty",
            institution_name="Test Institution",
            department="Computer Science",
            designation="Professor",
            research_areas=[],
            years_experience=5,
            technical_skills=[],
        )

        session.add(faculty)
        await session.commit()
        await session.refresh(faculty)
        faculty_id = faculty.id

    token = create_access_token(
        faculty_id,
        Role.academician,
    )

    headers = {"Authorization": f"Bearer {token}"}
    video_bytes = b"synthetic-video-storage-fixture"

    response = await client.post(
        "/academician/videos/upload",
        headers=headers,
        files={
            "file": (
                "fixture.mp4",
                video_bytes,
                "video/mp4",
            )
        },
        data={
            "title": "Private Storage Test Lecture",
            "subject": "Computer Science",
        },
    )

    assert response.status_code == 201, response.text

    payload = response.json()

    assert "storage_key" not in payload

    async with factory() as session:
        video = await session.get(
            FacultyVideo,
            UUID(payload["id"]),
        )

        assert video is not None
        assert video.faculty_id == faculty_id
        assert video.storage_key is not None
        assert video.video_url == (
            f"/uploads/videos/{video.storage_key}"
        )

        storage_root = (
            Path("/app/uploads/videos")
            if Path("/app/uploads").exists()
            else Path("./uploads/videos")
        )

        stored_file = storage_root / video.storage_key

        assert stored_file.is_file()
        assert stored_file.read_bytes() == video_bytes


    media_url = (
        f"/learning/faculty-videos/{payload['id']}/media"
    )

    assert payload["video_url"] == media_url

    owner_response = await client.get(
        media_url,
        headers=headers,
    )

    assert owner_response.status_code == 200
    assert owner_response.content == video_bytes

    assert (
        owner_response.headers["cache-control"]
        == "private, no-store"
    )

    assert (
        owner_response.headers["x-content-type-options"]
        == "nosniff"
    )

    range_response = await client.get(
        media_url,
        headers={
            **headers,
            "Range": "bytes=0-3",
        },
    )

    assert range_response.status_code == 206
    assert range_response.content == video_bytes[:4]

    async with factory() as session:
        student = Student(
            email="lecture-reader@example.test",
            password_hash=hash_password("TestPassword123"),
            full_name="Lecture Reader",
            university="Test Institution",
        )

        session.add(student)
        await session.commit()
        await session.refresh(student)

        student_token = create_access_token(
            student.id,
            Role.student,
        )

    student_headers = {
        "Authorization": f"Bearer {student_token}"
    }

    student_response = await client.get(
        media_url,
        headers=student_headers,
    )

    assert student_response.status_code == 200
    assert student_response.content == video_bytes

    async with factory() as session:
        lecture = await session.get(
            FacultyVideo,
            UUID(payload["id"]),
        )

        assert lecture is not None
        lecture.is_published = False

        await session.commit()

    restricted_response = await client.get(
        media_url,
        headers=student_headers,
    )

    assert restricted_response.status_code == 404

    owner_response = await client.get(
        media_url,
        headers=headers,
    )

    assert owner_response.status_code == 200
    assert owner_response.content == video_bytes

    stored_file.unlink()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("file_size", "expected_status"),
    [
        (63, 201),
        (64, 201),
        (65, 413),
        (0, 400),
    ],
)
async def test_faculty_video_upload_size_boundary(
    accepted_video_transport,
    api_client: tuple[
        httpx.AsyncClient,
        async_sessionmaker[AsyncSession],
    ],
    monkeypatch: pytest.MonkeyPatch,
    file_size: int,
    expected_status: int,
) -> None:
    from sqlalchemy import select

    from app.api import academicians
    from app.core.config import get_settings

    client, factory = api_client

    settings = get_settings().model_copy(
        update={"faculty_video_max_upload_bytes": 64}
    )

    monkeypatch.setattr(
        academicians,
        "get_settings",
        lambda: settings,
    )

    async with factory() as session:
        faculty = Academician(
            email="boundary-faculty@example.test",
            password_hash=hash_password("TestPassword123"),
            full_name="Boundary Test Faculty",
            institution_name="Test Institution",
            department="Computer Science",
            designation="Professor",
            research_areas=[],
            years_experience=5,
            technical_skills=[],
        )

        session.add(faculty)
        await session.commit()
        await session.refresh(faculty)
        faculty_id = faculty.id

    token = create_access_token(
        faculty_id,
        Role.academician,
    )

    storage_root = (
        Path("/app/uploads/videos")
        if Path("/app/uploads").exists()
        else Path("./uploads/videos")
    )

    before_files = set(storage_root.iterdir())

    response = await client.post(
        "/academician/videos/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "boundary.mp4",
                b"x" * file_size,
                "video/mp4",
            )
        },
        data={
            "title": "Upload Boundary Fixture",
            "subject": "Computer Science",
        },
    )

    assert response.status_code == expected_status, response.text

    async with factory() as session:
        records = (
            await session.scalars(
                select(FacultyVideo).where(
                    FacultyVideo.faculty_id == faculty_id
                )
            )
        ).all()

        after_files = set(storage_root.iterdir())

        if expected_status == 201:
            assert len(records) == 1
            assert records[0].storage_key is not None

            stored_file = storage_root / records[0].storage_key

            assert after_files - before_files == {stored_file}
            assert stored_file.read_bytes() == b"x" * file_size

            stored_file.unlink()
        else:
            assert not records
            assert after_files == before_files

@pytest.mark.asyncio
async def test_faculty_video_insufficient_storage(api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]], monkeypatch: pytest.MonkeyPatch) -> None:
    file_size = 16
    expected_status = 507
    from sqlalchemy import select

    from app.api import academicians
    from app.core.config import get_settings
    client, factory = api_client
    settings = get_settings().model_copy(update={'faculty_video_max_upload_bytes': 64, 'faculty_video_min_free_disk_bytes': 1073741824})
    monkeypatch.setattr(academicians, 'get_settings', lambda: settings)
    async with factory() as session:
        faculty = Academician(email='boundary-faculty@example.test', password_hash=hash_password('TestPassword123'), full_name='Boundary Test Faculty', institution_name='Test Institution', department='Computer Science', designation='Professor', research_areas=[], years_experience=5, technical_skills=[])
        session.add(faculty)
        await session.commit()
        await session.refresh(faculty)
        faculty_id = faculty.id
    token = create_access_token(faculty_id, Role.academician)
    storage_root = Path('/app/uploads/videos') if Path('/app/uploads').exists() else Path('./uploads/videos')
    before_files = set(storage_root.iterdir())
    response = await client.post('/academician/videos/upload', headers={'Authorization': f'Bearer {token}'}, files={'file': ('boundary.mp4', b'x' * file_size, 'video/mp4')}, data={'title': 'Upload Boundary Fixture', 'subject': 'Computer Science'})
    assert response.status_code == expected_status, response.text
    async with factory() as session:
        records = (await session.scalars(select(FacultyVideo).where(FacultyVideo.faculty_id == faculty_id))).all()
        after_files = set(storage_root.iterdir())
        if expected_status == 201:
            assert len(records) == 1
            assert records[0].storage_key is not None
            stored_file = storage_root / records[0].storage_key
            assert after_files - before_files == {stored_file}
            assert stored_file.read_bytes() == b'x' * file_size
            stored_file.unlink()
        else:
            assert not records
            assert after_files == before_files


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("disposition", "expected_status"),
    [
        ("accepted", 201),
        ("rejected", 415),
        ("unavailable", 503),
    ],
)
async def test_faculty_upload_validator_disposition(
    api_client: tuple[
        httpx.AsyncClient,
        async_sessionmaker[AsyncSession],
    ],
    disposition: str,
    expected_status: int,
) -> None:
    import json
    from unittest.mock import AsyncMock, Mock

    from sqlalchemy import select

    from app.api.academicians import get_faculty_video_validator
    from app.services.private_video_validator_client import (
        ValidatorResult,
    )

    client, factory = api_client

    async with factory() as session:
        faculty = Academician(
            email=f"validator-{disposition}@example.test",
            password_hash=hash_password("TestPassword123"),
            full_name="Validator Test Faculty",
            institution_name="Test Institution",
            department="Computer Science",
            designation="Professor",
            research_areas=[],
            years_experience=5,
            technical_skills=[],
        )

        session.add(faculty)
        await session.commit()
        await session.refresh(faculty)

        faculty_id = faculty.id

    token = create_access_token(
        faculty_id,
        Role.academician,
    )

    transport = Mock()

    if disposition == "accepted":
        transport.validate = AsyncMock(
            return_value=ValidatorResult(
                response=json.dumps({
                    "status": "accepted",
                    "extension": ".mp4",
                    "content_type": "video/mp4",
                }).encode(),
                exit_code=0,
            )
        )
    elif disposition == "rejected":
        transport.validate = AsyncMock(
            return_value=ValidatorResult(
                response=json.dumps({
                    "status": "rejected",
                    "code": "UNSUPPORTED_MEDIA",
                }).encode(),
                exit_code=1,
            )
        )
    else:
        transport.validate = AsyncMock(
            side_effect=OSError("Synthetic validator unavailable")
        )

    app.dependency_overrides[
        get_faculty_video_validator
    ] = lambda: transport

    root = (
        Path("/app/uploads/videos")
        if Path("/app/uploads").exists()
        else Path("./uploads/videos")
    )

    root.mkdir(parents=True, exist_ok=True)
    before = set(root.iterdir())

    try:
        response = await client.post(
            "/academician/videos/upload",
            headers={"Authorization": f"Bearer {token}"},
            data={
                "title": "Validation Test Lecture",
                "subject": "Computer Science",
            },
            files={
                "file": (
                    "fixture.mp4",
                    b"synthetic validation fixture",
                    "video/mp4",
                )
            },
        )

        assert response.status_code == expected_status, response.text

        transport.validate.assert_awaited_once()

        async with factory() as session:
            rows = (
                await session.scalars(
                    select(FacultyVideo).where(
                        FacultyVideo.faculty_id == faculty_id
                    )
                )
            ).all()

            if disposition == "accepted":
                assert len(rows) == 1

                key = rows[0].storage_key

                assert key is not None
                assert key.endswith(".mp4")
                assert len(key.removesuffix(".mp4")) == 32
                assert "fixture" not in key
                assert (root / key).is_file()

                assert response.json()["video_url"] == (
                    f"/learning/faculty-videos/{rows[0].id}/media"
                )

                (root / key).unlink()

            else:
                assert not rows

        assert set(root.iterdir()) == before

    finally:
        app.dependency_overrides.pop(
            get_faculty_video_validator,
            None,
        )


@pytest.fixture
def accepted_video_transport():
    """Isolate storage tests from actual media parsing."""

    from unittest.mock import AsyncMock, Mock

    from app.api.academicians import get_faculty_video_validator
    from app.services.private_video_validator_client import ValidatorResult

    transport = Mock()
    transport.validate = AsyncMock(
        return_value=ValidatorResult(
            response=(
                b'{"status":"accepted",'
                b'"extension":".mp4",'
                b'"content_type":"video/mp4"}'
            ),
            exit_code=0,
        )
    )

    app.dependency_overrides[
        get_faculty_video_validator
    ] = lambda: transport

    try:
        yield transport
    finally:
        app.dependency_overrides.pop(
            get_faculty_video_validator,
            None,
        )
