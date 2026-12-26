"""Regression tests for LSA-001 / LUM-001 password verification hardening."""

from collections.abc import AsyncGenerator

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db import Base, create_matching_view, get_session
from app.core.security import hash_password, verify_password
from app.main import app
from app.models import Academician, Admin, Institution, Recruiter, Student

FORBIDDEN_FALLBACK_PASSWORDS = ("demo123", "DemoPassword123", "password123")


@pytest_asyncio.fixture
async def api_client() -> AsyncGenerator[
    tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]], None
]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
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
    app.dependency_overrides.clear()
    await engine.dispose()


def test_verify_password_accepts_matching_bcrypt_hash() -> None:
    stored_hash = hash_password("SyntheticUniquePass!42")
    assert stored_hash.startswith("$2")
    assert verify_password("SyntheticUniquePass!42", stored_hash) is True


@pytest.mark.parametrize("demo_password", ["demo123", "DemoPassword123"])
def test_verify_password_accepts_legitimate_bcrypt_hashed_demo_password(
    demo_password: str,
) -> None:
    stored_hash = hash_password(demo_password)
    assert verify_password(demo_password, stored_hash) is True


@pytest.mark.parametrize("fallback_password", FORBIDDEN_FALLBACK_PASSWORDS)
def test_verify_password_rejects_fallback_passwords_for_other_hashes(
    fallback_password: str,
) -> None:
    stored_hash = hash_password("SyntheticUniquePass!42")
    assert verify_password(fallback_password, stored_hash) is False


def test_verify_password_rejects_mismatched_demo_passwords() -> None:
    demo123_hash = hash_password("demo123")
    demo_pw_hash = hash_password("DemoPassword123")

    assert verify_password("DemoPassword123", demo123_hash) is False
    assert verify_password("password123", demo123_hash) is False
    assert verify_password("demo123", demo_pw_hash) is False
    assert verify_password("password123", demo_pw_hash) is False


@pytest.mark.parametrize(
    "wrong_password",
    ["", "SyntheticUniquePass!43", "syntheticuniquepass!42", "WrongPassword123!"],
)
def test_verify_password_rejects_incorrect_passwords(wrong_password: str) -> None:
    stored_hash = hash_password("SyntheticUniquePass!42")
    assert verify_password(wrong_password, stored_hash) is False


@pytest.mark.parametrize(
    "malformed_hash",
    [
        "",
        "import_initial_placeholder",
        "not-a-bcrypt-hash",
        "$2b$12$invalidhashvalue",
        "plaintext-demo123",
    ],
)
@pytest.mark.parametrize(
    "candidate_password",
    ["SyntheticUniquePass!42", *FORBIDDEN_FALLBACK_PASSWORDS, ""],
)
def test_verify_password_rejects_malformed_hashes_without_fallback(
    malformed_hash: str,
    candidate_password: str,
) -> None:
    assert verify_password(candidate_password, malformed_hash) is False


@pytest.mark.asyncio
async def test_login_rejects_fallback_passwords_across_all_roles(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.api import auth as auth_api
    from app.core.config import get_settings

    client, factory = api_client
    base_settings = get_settings()
    monkeypatch.setattr(
        auth_api,
        "get_settings",
        lambda: base_settings.model_copy(update={"login_rate_limit_per_minute": 100}),
    )
    real_password = "SyntheticRolePassword!99"
    real_hash = hash_password(real_password)

    async with factory() as session:
        session.add_all(
            [
                Student(
                    email="student.sec@example.test",
                    password_hash=real_hash,
                    full_name="Synthetic Student",
                ),
                Recruiter(
                    email="recruiter.sec@example.test",
                    password_hash=real_hash,
                    company_name="Synthetic Corp",
                ),
                Academician(
                    email="faculty.sec@example.test",
                    password_hash=real_hash,
                    full_name="Synthetic Faculty",
                    institution_name="Synthetic Institute",
                    department="Computer Science",
                    designation="Professor",
                ),
                Institution(
                    email="institution.sec@example.test",
                    password_hash=real_hash,
                    institution_name="Synthetic University",
                    institution_code="SYN-001",
                ),
                Admin(
                    email="admin.sec@example.test",
                    password_hash=real_hash,
                ),
            ]
        )
        await session.commit()

    accounts = [
        ("student.sec@example.test", "student"),
        ("recruiter.sec@example.test", "recruiter"),
        ("faculty.sec@example.test", "academician"),
        ("institution.sec@example.test", "institution"),
        ("admin.sec@example.test", "admin"),
    ]

    for email, expected_role in accounts:
        ok_response = await client.post(
            "/auth/login",
            json={"email": email, "password": real_password},
        )
        assert ok_response.status_code == 200, ok_response.text
        assert ok_response.json()["role"] == expected_role

        for fallback_password in FORBIDDEN_FALLBACK_PASSWORDS:
            bad_response = await client.post(
                "/auth/login",
                json={"email": email, "password": fallback_password},
            )
            assert bad_response.status_code == 401, (
                f"Fallback password {fallback_password!r} unexpectedly authenticated {email}"
            )


@pytest.mark.asyncio
async def test_login_rejects_malformed_placeholder_hash_even_with_demo_passwords(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = api_client

    async with factory() as session:
        session.add(
            Student(
                email="imported.student@example.test",
                password_hash="import_initial_placeholder",
                full_name="Imported Student",
            )
        )
        await session.commit()

    for candidate in (*FORBIDDEN_FALLBACK_PASSWORDS, "import_initial_placeholder"):
        response = await client.post(
            "/auth/login",
            json={"email": "imported.student@example.test", "password": candidate},
        )
        assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_succeeds_for_properly_bcrypt_hashed_demo_account(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = api_client

    async with factory() as session:
        session.add(
            Student(
                email="demo.valid@example.test",
                password_hash=hash_password("demo123"),
                full_name="Synthetic Demo Student",
            )
        )
        await session.commit()

    ok_response = await client.post(
        "/auth/login",
        json={"email": "demo.valid@example.test", "password": "demo123"},
    )
    assert ok_response.status_code == 200
    assert ok_response.json()["role"] == "student"

    wrong_demo = await client.post(
        "/auth/login",
        json={"email": "demo.valid@example.test", "password": "DemoPassword123"},
    )
    assert wrong_demo.status_code == 401
