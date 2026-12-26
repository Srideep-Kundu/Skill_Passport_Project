"""Security regression tests for LSA-005 / LUM-002 JWT token-purpose separation."""

from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt  # type: ignore[import-untyped]
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api import auth as auth_api
from app.core import security
from app.core.db import Base, create_matching_view, get_session
from app.main import app
from app.models import (
    Academician,
    AccountEmail,
    Admin,
    Institution,
    Recruiter,
    Role,
    Student,
)

SYNTHETIC_JWT_SECRET = "synthetic-jwt-secret-for-unit-tests-only-32bytes"
SYNTHETIC_ALGORITHM = "HS256"


def _synthetic_settings() -> SimpleNamespace:
    return SimpleNamespace(
        jwt_secret=SYNTHETIC_JWT_SECRET,
        jwt_algorithm=SYNTHETIC_ALGORITHM,
        jwt_expire_minutes=60,
        password_reset_expire_minutes=30,
        environment="test",
    )


def _encode_custom_jwt(claims: dict[str, object], secret: str = SYNTHETIC_JWT_SECRET) -> str:
    return str(jwt.encode(claims, secret, algorithm=SYNTHETIC_ALGORITHM))


def _bearer(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


@pytest_asyncio.fixture
async def api_client() -> AsyncGenerator[
    tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]], None
]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    previous_override = app.dependency_overrides.get(get_session)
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
        if previous_override is not None:
            app.dependency_overrides[get_session] = previous_override
        else:
            app.dependency_overrides.pop(get_session, None)
        await engine.dispose()


class _FailIfQueriedSession:
    """AsyncSession stand-in that fails if any database lookup is attempted."""

    async def scalars(self, _stmt: object) -> object:
        raise AssertionError("Database account lookup must not execute for rejected token purpose")


def test_newly_issued_access_token_contains_exact_access_purpose(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    subject = uuid4()

    token = security.create_access_token(subject, Role.student)
    claims = jwt.decode(token, SYNTHETIC_JWT_SECRET, algorithms=[SYNTHETIC_ALGORITHM])

    assert claims["sub"] == str(subject)
    assert claims["role"] == "student"
    assert claims["purpose"] == "access"
    assert "exp" in claims


def test_newly_issued_reset_token_retains_exact_password_reset_purpose(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    subject = uuid4()

    token = security.create_password_reset_token(subject, Role.student, "user@example.test")
    claims = jwt.decode(token, SYNTHETIC_JWT_SECRET, algorithms=[SYNTHETIC_ALGORITHM])

    assert claims["sub"] == str(subject)
    assert claims["role"] == "student"
    assert claims["email"] == "user@example.test"
    assert claims["purpose"] == "password_reset"
    assert "exp" in claims


@pytest.mark.asyncio
async def test_valid_access_token_authenticates_for_all_five_roles(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, factory = api_client
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    pw_hash = security.hash_password("SyntheticRolePass!1")

    async with factory() as session:
        accounts: list[Student | Recruiter | Academician | Institution | Admin] = [
            Student(email="s@example.test", password_hash=pw_hash, full_name="Synthetic Student"),
            Recruiter(email="r@example.test", password_hash=pw_hash, company_name="Synthetic Corp"),
            Academician(
                email="f@example.test",
                password_hash=pw_hash,
                full_name="Synthetic Faculty",
                institution_name="Synthetic Institute",
                department="CS",
                designation="Professor",
            ),
            Institution(
                email="i@example.test",
                password_hash=pw_hash,
                institution_name="Synthetic University",
                institution_code="SYN-TP-1",
            ),
            Admin(email="a@example.test", password_hash=pw_hash),
        ]
        session.add_all(accounts)
        await session.commit()

        for account in accounts:
            token = security.create_access_token(account.id, account.role)
            principal = await security.current_principal(_bearer(token), session)
            assert principal.id == account.id
            assert principal.role == account.role


@pytest.mark.asyncio
async def test_genuine_password_reset_token_rejected_by_access_auth_without_db_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    reset_token = security.create_password_reset_token(uuid4(), Role.student, "s@example.test")

    with pytest.raises(HTTPException) as raised:
        await security.current_principal(_bearer(reset_token), _FailIfQueriedSession())  # type: ignore[arg-type]

    assert raised.value.status_code == 401
    assert raised.value.detail == "Invalid authentication token"


@pytest.mark.asyncio
async def test_genuine_password_reset_token_rejected_by_protected_api_endpoint(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)

    async with factory() as session:
        student = Student(
            email="reset.api@example.test",
            password_hash=security.hash_password("SyntheticPass!1"),
            full_name="Reset API Student",
        )
        session.add(student)
        await session.commit()
        student_id = student.id

    reset_token = security.create_password_reset_token(student_id, Role.student, "reset.api@example.test")
    response = await client.get(
        "/passport/me",
        headers={"Authorization": f"Bearer {reset_token}"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid authentication token"


@pytest.mark.asyncio
async def test_legacy_access_token_without_purpose_rejected_without_db_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    legacy_token = _encode_custom_jwt(
        {
            "sub": str(uuid4()),
            "role": "student",
            "exp": datetime.now(UTC) + timedelta(minutes=30),
        }
    )

    with pytest.raises(HTTPException) as raised:
        await security.current_principal(_bearer(legacy_token), _FailIfQueriedSession())  # type: ignore[arg-type]

    assert raised.value.status_code == 401
    assert raised.value.detail == "Invalid authentication token"


@pytest.mark.parametrize(
    "bad_purpose",
    [None, "", "unknown", "ACCESS", "Access", "password_reset", "refresh", 123, True, ["access"], {"value": "access"}],
)
@pytest.mark.asyncio
async def test_invalid_and_non_string_purposes_rejected_without_db_lookup(
    monkeypatch: pytest.MonkeyPatch,
    bad_purpose: object,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    token = _encode_custom_jwt(
        {
            "sub": str(uuid4()),
            "role": "student",
            "purpose": bad_purpose,
            "exp": datetime.now(UTC) + timedelta(minutes=30),
        }
    )

    with pytest.raises(HTTPException) as raised:
        await security.current_principal(_bearer(token), _FailIfQueriedSession())  # type: ignore[arg-type]

    assert raised.value.status_code == 401
    assert raised.value.detail == "Invalid authentication token"


def test_access_token_rejected_by_password_reset_verifier(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    access_token = security.create_access_token(uuid4(), Role.student)

    with pytest.raises(HTTPException) as raised:
        security.verify_password_reset_token(access_token)

    assert raised.value.status_code == 400
    assert raised.value.detail == "Invalid password reset token."


def test_valid_password_reset_token_accepted_by_password_reset_verifier(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    subject = uuid4()
    reset_token = security.create_password_reset_token(subject, Role.recruiter, "rec@example.test")

    verified_id, verified_role, verified_email = security.verify_password_reset_token(reset_token)
    assert verified_id == subject
    assert verified_role == "recruiter"
    assert verified_email == "rec@example.test"


@pytest.mark.asyncio
async def test_expired_access_and_reset_tokens_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    expired_time = datetime.now(UTC) - timedelta(minutes=5)
    expired_access = _encode_custom_jwt(
        {"sub": str(uuid4()), "role": "student", "purpose": "access", "exp": expired_time}
    )
    expired_reset = _encode_custom_jwt(
        {
            "sub": str(uuid4()),
            "role": "student",
            "email": "s@example.test",
            "purpose": "password_reset",
            "exp": expired_time,
        }
    )

    with pytest.raises(HTTPException) as access_raised:
        await security.current_principal(_bearer(expired_access), _FailIfQueriedSession())  # type: ignore[arg-type]
    assert access_raised.value.status_code == 401
    assert "expired" in str(access_raised.value.detail).lower()

    with pytest.raises(HTTPException) as reset_raised:
        security.verify_password_reset_token(expired_reset)
    assert reset_raised.value.status_code == 400
    assert "expired" in str(reset_raised.value.detail).lower()


@pytest.mark.asyncio
async def test_invalid_signature_and_malformed_jwts_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    wrong_sig_token = _encode_custom_jwt(
        {
            "sub": str(uuid4()),
            "role": "student",
            "purpose": "access",
            "exp": datetime.now(UTC) + timedelta(minutes=30),
        },
        secret="different-signing-secret-not-accepted-32bytes",
    )

    for bad_token in (wrong_sig_token, "not-a-jwt", "a.b.c"):
        with pytest.raises(HTTPException) as access_raised:
            await security.current_principal(_bearer(bad_token), _FailIfQueriedSession())  # type: ignore[arg-type]
        assert access_raised.value.status_code == 401
        assert access_raised.value.detail == "Invalid authentication token"


@pytest.mark.asyncio
async def test_rbac_remains_effective_for_valid_access_tokens(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)

    async with factory() as session:
        student = Student(
            email="rbac.student@example.test",
            password_hash=security.hash_password("SyntheticPass!1"),
            full_name="RBAC Student",
        )
        session.add(student)
        await session.commit()
        token = security.create_access_token(student.id, Role.student)

    ok_res = await client.get("/passport/me", headers={"Authorization": f"Bearer {token}"})
    assert ok_res.status_code == 200

    forbidden_res = await client.get(
        "/institution/analytics",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert forbidden_res.status_code == 403


@pytest.mark.asyncio
async def test_complete_synthetic_password_recovery_flow_succeeds(
    api_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory = api_client
    monkeypatch.setattr(security, "get_settings", _synthetic_settings)
    sent_messages: list[dict[str, str]] = []

    async def fake_send_email(
        *,
        to_email: str,
        reset_token: str,
        recipient_name: str | None = None,
    ) -> dict[str, object]:
        sent_messages.append({"to_email": to_email, "reset_token": reset_token})
        return {"sent": True, "mode": "test", "reset_url": "https://example.test/reset"}

    monkeypatch.setattr(auth_api, "send_password_reset_email", fake_send_email)

    async with factory() as session:
        student = Student(
            email="recover@example.test",
            password_hash=security.hash_password("InitialSyntheticPass!1"),
            full_name="Recover Student",
        )
        session.add(student)
        await session.flush()
        session.add(AccountEmail(email=student.email, account_id=student.id, role=Role.student))
        await session.commit()

    forgot_res = await client.post("/auth/forgot-password", json={"email": "recover@example.test"})
    assert forgot_res.status_code == 200
    assert len(sent_messages) == 1
    reset_token = sent_messages[0]["reset_token"]

    # Reset token cannot authenticate as Bearer access token
    denied_res = await client.get(
        "/passport/me",
        headers={"Authorization": f"Bearer {reset_token}"},
    )
    assert denied_res.status_code == 401

    # Reset token succeeds for verifying and resetting password
    verify_res = await client.post("/auth/verify-reset-token", json={"token": reset_token})
    assert verify_res.status_code == 200
    assert verify_res.json()["valid"] is True

    reset_res = await client.post(
        "/auth/reset-password",
        json={"token": reset_token, "new_password": "NewSyntheticPass!2"},
    )
    assert reset_res.status_code == 200

    # Login with new password yields valid access token that authenticates
    login_res = await client.post(
        "/auth/login",
        json={"email": "recover@example.test", "password": "NewSyntheticPass!2"},
    )
    assert login_res.status_code == 200
    new_access_token = login_res.json()["access_token"]
    passport_res = await client.get(
        "/passport/me",
        headers={"Authorization": f"Bearer {new_access_token}"},
    )
    assert passport_res.status_code == 200
