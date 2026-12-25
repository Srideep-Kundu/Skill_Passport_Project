"""Security regression tests for LSA-003A / LUM-004 demo seeding hardening."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db import Base, create_matching_view, get_session
from app.core.security import create_access_token, hash_password
from app.main import app, lifespan
from app.models import (
    Academician,
    AccountEmail,
    Institution,
    LearningCourse,
    PlacementDrive,
    Recruiter,
    Student,
)
from seed import seed_demo_data as seed_demo_module
from seed import seed_sih_ecosystem as seed_sih_module
from seed import seed_skills as seed_skills_module


@pytest_asyncio.fixture
async def api_client() -> AsyncGenerator[
    tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]], None
]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    previous_override = app.dependency_overrides.get(get_session)
    had_override = get_session in app.dependency_overrides
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await create_matching_view(connection)

        async def override_session() -> AsyncGenerator[AsyncSession, None]:
            async with factory() as session:
                yield session

        app.dependency_overrides[get_session] = override_session
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client, factory
    finally:
        if had_override:
            app.dependency_overrides[get_session] = previous_override
        else:
            app.dependency_overrides.pop(get_session, None)
        await engine.dispose()


def _install_seeder_spies(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[list[str], list[str]]:
    demo_calls: list[str] = []
    sih_calls: list[str] = []

    async def track_demo() -> None:
        demo_calls.append("seed_demo_data")

    async def track_sih() -> None:
        sih_calls.append("seed_sih_ecosystem")

    monkeypatch.setenv("APP_ENV", "demo")
    monkeypatch.setattr(seed_demo_module, "seed_demo_data", track_demo)
    monkeypatch.setattr(seed_sih_module, "seed_sih_ecosystem", track_sih)
    monkeypatch.setattr(
        seed_demo_module,
        "get_settings",
        lambda: SimpleNamespace(
            environment="demo",
            semantic_matching_enabled=True,
            embedding_provider="deterministic_test",
        ),
        raising=False,
    )
    monkeypatch.setattr(
        seed_sih_module,
        "get_settings",
        lambda: SimpleNamespace(environment="demo"),
        raising=False,
    )
    return demo_calls, sih_calls


@pytest.mark.parametrize(
    "env_value",
    ["production", "development", "staging", "", "unknown", "DEMO", "TEST", "Demo", "Test"],
)
@pytest.mark.asyncio
async def test_seed_sih_ecosystem_rejects_unauthorized_environments_before_db_session(
    monkeypatch: pytest.MonkeyPatch,
    env_value: str,
) -> None:
    session_called = False

    def fail_if_session_created() -> None:
        nonlocal session_called
        session_called = True
        raise AssertionError("SessionLocal must not be called for unauthorized environments")

    monkeypatch.setenv("APP_ENV", env_value)
    monkeypatch.setattr(seed_sih_module, "SessionLocal", fail_if_session_created)
    monkeypatch.setattr(
        seed_sih_module,
        "get_settings",
        lambda: SimpleNamespace(environment=env_value),
        raising=False,
    )

    with pytest.raises(RuntimeError, match="APP_ENV=demo or APP_ENV=test") as raised:
        await seed_sih_module.seed_sih_ecosystem()

    assert session_called is False
    message = str(raised.value)
    assert "postgresql" not in message.lower()
    assert "redis" not in message.lower()
    assert "password" not in message.lower()


@pytest.mark.parametrize("env_value", ["demo", "test"])
@pytest.mark.asyncio
async def test_seed_sih_ecosystem_allows_demo_and_test_environments(
    monkeypatch: pytest.MonkeyPatch,
    env_value: str,
) -> None:
    class StopAtSessionBoundaryError(Exception):
        pass

    reached_session = False

    def stop_at_session() -> None:
        nonlocal reached_session
        reached_session = True
        raise StopAtSessionBoundaryError("authorized boundary reached")

    monkeypatch.setenv("APP_ENV", env_value)
    monkeypatch.setattr(seed_sih_module, "SessionLocal", stop_at_session)
    monkeypatch.setattr(
        seed_sih_module,
        "get_settings",
        lambda: SimpleNamespace(environment=env_value),
        raising=False,
    )

    with pytest.raises(StopAtSessionBoundaryError):
        await seed_sih_module.seed_sih_ecosystem()

    assert reached_session is True


@pytest.mark.parametrize("skills_count", [0, 5])
@pytest.mark.asyncio
async def test_startup_lifespan_never_invokes_demo_seeders(
    monkeypatch: pytest.MonkeyPatch,
    skills_count: int,
) -> None:
    from app import main as main_module
    from app.core import db as db_module

    skills_calls = 0
    demo_calls = 0
    sih_calls = 0

    async def fake_seed_skills() -> None:
        nonlocal skills_calls
        skills_calls += 1

    async def fake_seed_demo() -> None:
        nonlocal demo_calls
        demo_calls += 1

    async def fake_seed_sih() -> None:
        nonlocal sih_calls
        sih_calls += 1

    class FakeResult:
        def scalar(self) -> int:
            return skills_count

    class FakeConn:
        async def execute(self, _stmt: object) -> FakeResult:
            return FakeResult()

        async def run_sync(self, _fn: object) -> None:
            return None

    class FakeEngine:
        @asynccontextmanager
        async def begin(self) -> AsyncGenerator[FakeConn, None]:
            yield FakeConn()

    async def fake_create_matching_view(_conn: object) -> None:
        return None

    monkeypatch.setattr(main_module, "configure_logging", lambda _lvl: None)
    monkeypatch.setattr(
        main_module,
        "get_settings",
        lambda: SimpleNamespace(log_level="INFO", validate_for_runtime=lambda: None),
    )
    monkeypatch.setattr(db_module, "engine", FakeEngine())
    monkeypatch.setattr(db_module, "create_matching_view", fake_create_matching_view)
    monkeypatch.setattr(seed_skills_module, "seed_skills", fake_seed_skills)
    monkeypatch.setattr(seed_demo_module, "seed_demo_data", fake_seed_demo)
    monkeypatch.setattr(seed_sih_module, "seed_sih_ecosystem", fake_seed_sih)

    async with lifespan(app):
        pass

    assert skills_calls == (1 if skills_count == 0 else 0)
    assert demo_calls == 0
    assert sih_calls == 0


@pytest.mark.asyncio
async def test_empty_unauthenticated_assessment_listing_does_not_seed(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = api_client
    demo_calls, sih_calls = _install_seeder_spies(monkeypatch)

    response = await client.get("/assessments")

    assert response.status_code == 200
    assert response.json() == []
    assert demo_calls == []
    assert sih_calls == []


@pytest.mark.asyncio
async def test_empty_learning_catalog_does_not_seed(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    demo_calls, sih_calls = _install_seeder_spies(monkeypatch)

    async with factory() as session:
        student = Student(
            email="learn.empty@example.test",
            password_hash=hash_password("SyntheticPass!1"),
            full_name="Synthetic Student",
        )
        session.add(student)
        await session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(student.id, 'student')}"}

    response = await client.get("/learning/courses", headers=headers)

    assert response.status_code == 200
    assert response.json() == []
    assert demo_calls == []
    assert sih_calls == []


@pytest.mark.asyncio
async def test_filtered_empty_learning_catalog_with_populated_table_does_not_seed(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    demo_calls, sih_calls = _install_seeder_spies(monkeypatch)

    async with factory() as session:
        student = Student(
            email="learn.filtered@example.test",
            password_hash=hash_password("SyntheticPass!1"),
            full_name="Synthetic Student",
        )
        course = LearningCourse(
            title="Synthetic Backend Systems Course",
            provider="Synthetic Academy",
            category="Backend Engineering",
            url="https://example.test/courses/backend",
            description="Populated synthetic course in a different category.",
        )
        session.add_all([student, course])
        await session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(student.id, 'student')}"}

    async with factory() as session:
        existing_courses = list((await session.scalars(select(LearningCourse))).all())
        assert len(existing_courses) == 1
        assert existing_courses[0].category == "Backend Engineering"

    response = await client.get(
        "/learning/courses?category=nonexistent-category",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == []
    assert demo_calls == []
    assert sih_calls == []


@pytest.mark.asyncio
async def test_empty_placement_listing_does_not_seed(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    demo_calls, sih_calls = _install_seeder_spies(monkeypatch)

    async with factory() as session:
        student = Student(
            email="placement.empty@example.test",
            password_hash=hash_password("SyntheticPass!1"),
            full_name="Synthetic Student",
        )
        session.add(student)
        await session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(student.id, 'student')}"}

    response = await client.get("/placements/drives", headers=headers)

    assert response.status_code == 200
    assert response.json() == []
    assert demo_calls == []
    assert sih_calls == []


@pytest.mark.asyncio
async def test_recruiter_filtered_empty_placement_listing_with_populated_table_does_not_seed(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    demo_calls, sih_calls = _install_seeder_spies(monkeypatch)

    async with factory() as session:
        owner_recruiter = Recruiter(
            email="owner.recruiter@example.test",
            password_hash=hash_password("SyntheticPass!1"),
            company_name="Owner Corp",
        )
        other_recruiter = Recruiter(
            email="other.recruiter@example.test",
            password_hash=hash_password("SyntheticPass!2"),
            company_name="Other Corp",
        )
        session.add_all([owner_recruiter, other_recruiter])
        await session.flush()
        drive = PlacementDrive(
            recruiter_id=owner_recruiter.id,
            company_name="Owner Corp",
            title="Synthetic Campus Drive",
            description="Existing drive owned by another recruiter.",
            role_type="Software Engineer",
            drive_date=datetime(2026, 9, 1, 9, 0, tzinfo=UTC),
        )
        session.add(drive)
        await session.commit()
        other_headers = {
            "Authorization": f"Bearer {create_access_token(other_recruiter.id, 'recruiter')}"
        }
        owner_id = owner_recruiter.id

    async with factory() as session:
        existing_drives = list((await session.scalars(select(PlacementDrive))).all())
        assert len(existing_drives) == 1
        assert existing_drives[0].recruiter_id == owner_id

    response = await client.get("/placements/drives", headers=other_headers)

    assert response.status_code == 200
    assert response.json() == []
    assert demo_calls == []
    assert sih_calls == []


@pytest.mark.asyncio
async def test_empty_external_job_listing_does_not_seed(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    demo_calls, sih_calls = _install_seeder_spies(monkeypatch)

    async with factory() as session:
        student = Student(
            email="jobs.empty@example.test",
            password_hash=hash_password("SyntheticPass!1"),
            full_name="Synthetic Student",
        )
        session.add(student)
        await session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(student.id, 'student')}"}

    response = await client.get("/external-jobs", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"page": 1, "page_size": 20, "total": 0, "items": []}
    assert demo_calls == []
    assert sih_calls == []


@pytest.mark.asyncio
async def test_empty_student_match_listing_does_not_seed(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    demo_calls, sih_calls = _install_seeder_spies(monkeypatch)

    async with factory() as session:
        student = Student(
            email="matches.empty@example.test",
            password_hash=hash_password("SyntheticPass!1"),
            full_name="Synthetic Student",
        )
        session.add(student)
        await session.commit()
        headers = {"Authorization": f"Bearer {create_access_token(student.id, 'student')}"}

    response = await client.get("/students/me/matches", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"page": 1, "page_size": 20, "total": 0, "items": []}
    assert demo_calls == []
    assert sih_calls == []


@pytest.mark.asyncio
async def test_seed_sih_ecosystem_preserves_all_six_existing_account_password_hashes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await create_matching_view(connection)

        original_hashes = {
            "maya@example.demo": hash_password("OriginalStudentPass!1"),
            "recruiter.demo@technova.com": hash_password("OriginalRecruiterDemo!2"),
            "recruiter@example.demo": hash_password("OriginalRecruiterEx!3"),
            "faculty.demo@example.com": hash_password("OriginalFacultyPass!4"),
            "institution.demo@example.com": hash_password("OriginalInstDemo!5"),
            "dean@example.demo": hash_password("OriginalInstDean!6"),
        }

        async with factory() as session:
            session.add_all(
                [
                    Student(
                        email="maya@example.demo",
                        password_hash=original_hashes["maya@example.demo"],
                        full_name="Before Refresh Student",
                        university="Before Refresh University",
                        recruiter_evidence_consent=False,
                    ),
                    Recruiter(
                        email="recruiter.demo@technova.com",
                        password_hash=original_hashes["recruiter.demo@technova.com"],
                        company_name="Before Refresh Corp",
                    ),
                    Recruiter(
                        email="recruiter@example.demo",
                        password_hash=original_hashes["recruiter@example.demo"],
                        company_name="Before Refresh Ex Corp",
                    ),
                    Academician(
                        email="faculty.demo@example.com",
                        password_hash=original_hashes["faculty.demo@example.com"],
                        full_name="Before Refresh Faculty",
                        institution_name="Before Refresh Institute",
                        department="CS",
                        designation="Lecturer",
                    ),
                    Institution(
                        email="institution.demo@example.com",
                        password_hash=original_hashes["institution.demo@example.com"],
                        institution_name="Before Refresh Inst Demo",
                        institution_code="EX-DEMO-1",
                    ),
                    Institution(
                        email="dean@example.demo",
                        password_hash=original_hashes["dean@example.demo"],
                        institution_name="Before Refresh Dean Inst",
                        institution_code="EX-DEAN-1",
                    ),
                ]
            )
            await session.commit()

        monkeypatch.setenv("APP_ENV", "test")
        monkeypatch.setattr(seed_sih_module, "SessionLocal", factory)
        monkeypatch.setattr(
            seed_sih_module,
            "get_settings",
            lambda: SimpleNamespace(environment="test"),
            raising=False,
        )

        await seed_sih_module.seed_sih_ecosystem()

        async with factory() as session:
            st = (
                await session.scalars(select(Student).where(Student.email == "maya@example.demo"))
            ).one()
            rec_demo = (
                await session.scalars(
                    select(Recruiter).where(Recruiter.email == "recruiter.demo@technova.com")
                )
            ).one()
            rec_ex = (
                await session.scalars(
                    select(Recruiter).where(Recruiter.email == "recruiter@example.demo")
                )
            ).one()
            fac = (
                await session.scalars(
                    select(Academician).where(Academician.email == "faculty.demo@example.com")
                )
            ).one()
            inst_demo = (
                await session.scalars(
                    select(Institution).where(Institution.email == "institution.demo@example.com")
                )
            ).one()
            inst_dean = (
                await session.scalars(
                    select(Institution).where(Institution.email == "dean@example.demo")
                )
            ).one()

            # Confirm all six update branches genuinely executed.
            assert st.full_name == "Maya Rivera"
            assert st.recruiter_evidence_consent is True
            assert rec_demo.company_name == "TechNova AI Solutions"
            assert (
                await session.scalar(
                    select(AccountEmail.email).where(AccountEmail.email == "recruiter@example.demo")
                )
                == "recruiter@example.demo"
            )
            assert fac.full_name == "Dr. Ananya Sharma"
            assert inst_demo.institution_name == "National Institute of Technology Demo University"
            assert (
                await session.scalar(
                    select(AccountEmail.email).where(AccountEmail.email == "dean@example.demo")
                )
                == "dean@example.demo"
            )

            # Collect all six password-hash comparisons before asserting.
            account_records = [
                ("student:maya@example.demo", st.password_hash, original_hashes["maya@example.demo"]),
                (
                    "recruiter:recruiter.demo@technova.com",
                    rec_demo.password_hash,
                    original_hashes["recruiter.demo@technova.com"],
                ),
                (
                    "recruiter:recruiter@example.demo",
                    rec_ex.password_hash,
                    original_hashes["recruiter@example.demo"],
                ),
                (
                    "academician:faculty.demo@example.com",
                    fac.password_hash,
                    original_hashes["faculty.demo@example.com"],
                ),
                (
                    "institution:institution.demo@example.com",
                    inst_demo.password_hash,
                    original_hashes["institution.demo@example.com"],
                ),
                (
                    "institution:dean@example.demo",
                    inst_dean.password_hash,
                    original_hashes["dean@example.demo"],
                ),
            ]
            overwritten_accounts = [
                label
                for label, actual_hash, expected_hash in account_records
                if actual_hash != expected_hash
            ]
            assert overwritten_accounts == [], (
                f"Existing account password hashes were overwritten: {overwritten_accounts}"
            )
    finally:
        await engine.dispose()
