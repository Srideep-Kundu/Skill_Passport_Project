"""Tests for DigiLocker Verifiable Credential Service and API endpoints."""

import uuid

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.db import Base, create_matching_view, get_session
from app.core.security import create_access_token
from app.main import app
from app.models import (
    AuditLog,
    Evidence,
    EvidenceType,
    ExtractionJob,
    Role,
    Student,
    StudentDigiLockerAccount,
    VerificationCheck,
)
from app.services import aadhaar_gateway_service, digilocker_service
from app.services.digilocker_service import (
    DIGILOCKER_UNAVAILABLE_MESSAGE,
    DigiLockerUnavailableError,
    generate_auth_params,
    get_available_academic_credentials,
    is_simulated_digilocker_allowed,
    sanitize_pii,
)
from app.services.verification_service import verify_github_evidence


@pytest_asyncio.fixture
async def digilocker_client():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await create_matching_view(connection)

    async def override_session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, factory
    app.dependency_overrides.clear()
    await engine.dispose()


def test_digilocker_pii_sanitization():
    """Verify that demographic and sensitive PII attributes are rigorously redacted."""
    raw_transcript = (
        "Student Name: John Doe\n"
        "Aadhaar Number: 2345 6789 0123\n"
        "DOB: 15/08/2003\n"
        "Gender: Male\n"
        "Category: General / OBC\n"
        "Address: Flat 402, Green Park Avenue, New Delhi - 110016\n"
        "Course: Deep Learning Specialization\n"
        "Score: 95% (Elite + Gold)\n"
    )

    sanitized = sanitize_pii(raw_transcript)

    assert "2345 6789 0123" not in sanitized
    assert "[REDACTED_IDENTITY_ID]" in sanitized
    assert "15/08/2003" not in sanitized
    assert "[REDACTED_DOB]" in sanitized
    assert "Male" not in sanitized
    assert "[REDACTED_GENDER]" in sanitized
    assert "General" not in sanitized
    assert "[REDACTED_CATEGORY]" in sanitized
    assert "Green Park Avenue" not in sanitized
    assert "[REDACTED_ADDRESS]" in sanitized

    # Legitimate academic skills and grades MUST be preserved
    assert "Deep Learning Specialization" in sanitized
    assert "95%" in sanitized


def test_digilocker_auth_params(monkeypatch: pytest.MonkeyPatch):
    """Simulated auth parameters use a local synthetic URI and never hit the live provider."""
    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(
            update={"environment": "test", "digilocker_client_id": None}
        ),
    )
    params = generate_auth_params(redirect_uri="http://localhost:5173/callback")
    assert params["auth_url"].startswith("local-demo://digilocker/simulated-authorize?")
    assert "meripehchan.gov.in" not in params["auth_url"]
    assert "simulated=true" in params["auth_url"]
    assert "state" in params
    assert params["client_id"] == "simulated-demo-client"


def test_available_academic_credentials(monkeypatch: pytest.MonkeyPatch):
    """Verify simulated demo credentials are never marked cryptographically verified."""
    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(update={"environment": "demo"}),
    )
    docs = get_available_academic_credentials()
    assert len(docs) >= 3

    nptel = next(d for d in docs if "nptel" in d.issuer_id)
    assert nptel.metadata.signature_verified is False
    assert nptel.metadata.simulated is True
    assert nptel.metadata.verification_source == "simulated_demo"
    assert len(nptel.metadata.cert_sha256) == 64
    assert len(nptel.verifiable_skills) > 0


@pytest.mark.parametrize(
    "env_value",
    [
        "production",
        "PRODUCTION",
        "development",
        "staging",
        "",
        "Demo",
        "TEST",
        "demo ",
        " test",
        "unknown",
    ],
)
def test_simulated_digilocker_env_allowlist_fails_closed(
    env_value: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only exact 'demo' and 'test' environments allow simulated DigiLocker flows."""
    assert is_simulated_digilocker_allowed(env_value) is False
    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(
            update={
                "environment": env_value,
                "digilocker_client_id": "DUMMY_CLIENT_ID",
                "digilocker_client_secret": "DUMMY_CLIENT_SECRET",
            }
        ),
    )
    assert get_available_academic_credentials() == []
    with pytest.raises(DigiLockerUnavailableError, match=DIGILOCKER_UNAVAILABLE_MESSAGE):
        generate_auth_params(redirect_uri="http://localhost:5173/callback")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "env_value",
    [
        "production",
        "development",
        "staging",
        "",
        "Demo",
        "TEST",
        "unknown",
    ],
)
async def test_digilocker_endpoints_reject_non_allowlisted_environments_without_mutations(
    digilocker_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
    env_value: str,
) -> None:
    """Simulated linking and import fail closed with zero DB side effects outside demo/test."""
    client, factory = digilocker_client
    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(
            update={
                "environment": env_value,
                "digilocker_client_id": "DUMMY_CLIENT_ID",
                "digilocker_client_secret": "DUMMY_CLIENT_SECRET",
            }
        ),
    )

    student_id = uuid.uuid4()
    async with factory() as session:
        session.add(
            Student(
                id=student_id,
                email=f"digi_deny_{uuid.uuid4().hex[:6]}@example.com",
                password_hash="mockhash",
                full_name="DigiLocker Denied Student",
            )
        )
        await session.commit()

    headers = {"Authorization": f"Bearer {create_access_token(student_id, role=Role.student.value)}"}

    auth_resp = await client.get("/digilocker/auth-url", headers=headers)
    assert auth_resp.status_code == 503
    assert auth_resp.json()["detail"] == DIGILOCKER_UNAVAILABLE_MESSAGE

    cb_resp = await client.post(
        "/digilocker/callback",
        json={"code": "forged_code_123", "state": "forged_state", "apaar_id": "APAAR-9901-2025"},
        headers=headers,
    )
    assert cb_resp.status_code == 503
    assert cb_resp.json()["detail"] == DIGILOCKER_UNAVAILABLE_MESSAGE

    docs_resp = await client.get("/digilocker/documents", headers=headers)
    assert docs_resp.status_code == 200
    assert docs_resp.json() == []

    import_resp = await client.post(
        "/digilocker/import",
        json={"doc_id": "NPTEL-DL-2025-9921"},
        headers=headers,
    )
    assert import_resp.status_code == 503
    assert import_resp.json()["detail"] == DIGILOCKER_UNAVAILABLE_MESSAGE

    async with factory() as session:
        assert (await session.execute(select(StudentDigiLockerAccount))).scalars().all() == []
        assert (await session.execute(select(Evidence))).scalars().all() == []
        assert (await session.execute(select(VerificationCheck))).scalars().all() == []
        assert (await session.execute(select(ExtractionJob))).scalars().all() == []
        assert (await session.execute(select(AuditLog))).scalars().all() == []


@pytest.mark.asyncio
async def test_legacy_linked_digilocker_account_not_reported_provider_verified(
    digilocker_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Legacy linked accounts must never claim genuine provider verification in production."""
    client, factory = digilocker_client
    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(
            update={
                "environment": "production",
                "digilocker_client_id": "DUMMY_CLIENT_ID",
                "digilocker_client_secret": "DUMMY_CLIENT_SECRET",
            }
        ),
    )

    student_id = uuid.uuid4()
    async with factory() as session:
        session.add(
            Student(
                id=student_id,
                email=f"digi_legacy_{uuid.uuid4().hex[:6]}@example.com",
                password_hash="mockhash",
                full_name="Legacy Linked Student",
            )
        )
        session.add(
            StudentDigiLockerAccount(
                student_id=student_id,
                digilocker_id_hash="a" * 64,
                is_linked=True,
            )
        )
        await session.commit()

    headers = {"Authorization": f"Bearer {create_access_token(student_id, role=Role.student.value)}"}
    status_resp = await client.get("/digilocker/status", headers=headers)
    assert status_resp.status_code == 200
    body = status_resp.json()
    assert body["is_linked"] is True
    assert body["provider_verified"] is False
    assert body["is_simulated"] is False
    assert body["available_documents_count"] == 0


@pytest.mark.asyncio
async def test_production_rejection_preserves_existing_records_and_simulated_cannot_overwrite(
    digilocker_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rejected production calls and simulated callbacks preserve existing identity/evidence records."""
    client, factory = digilocker_client
    base = get_settings()
    student_id = uuid.uuid4()
    existing_ev_id = uuid.uuid4()

    async with factory() as session:
        session.add(
            Student(
                id=student_id,
                email=f"digi_preserve_{uuid.uuid4().hex[:6]}@example.com",
                password_hash="mockhash",
                full_name="Preserved Student",
            )
        )
        session.add(
            StudentDigiLockerAccount(
                student_id=student_id,
                digilocker_id_hash="f" * 64,
                apaar_id_hash="e" * 64,
                is_linked=True,
            )
        )
        session.add(
            Evidence(
                id=existing_ev_id,
                student_id=student_id,
                evidence_type=EvidenceType.certification,
                title="Existing Evidence",
                description="Must remain intact",
                external_url="in.gov.digilocker.swayam.nptel",
            )
        )
        await session.commit()

    headers = {"Authorization": f"Bearer {create_access_token(student_id, role=Role.student.value)}"}

    # Production rejections leave existing account and evidence unchanged
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(update={"environment": "production"}),
    )
    assert (await client.post("/digilocker/callback", json={"code": "x", "state": "y"}, headers=headers)).status_code == 503
    assert (await client.post("/digilocker/import", json={"doc_id": "NPTEL-DL-2025-9921"}, headers=headers)).status_code == 503

    # Simulated demo callback cannot overwrite existing verified account record
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(update={"environment": "demo"}),
    )
    conflict_resp = await client.post(
        "/digilocker/callback",
        json={"code": "sim_code", "state": "sim_state", "aadhaar_number": "123456789012"},
        headers=headers,
    )
    assert conflict_resp.status_code == 409

    async with factory() as session:
        acc = (
            await session.execute(
                select(StudentDigiLockerAccount).where(StudentDigiLockerAccount.student_id == student_id)
            )
        ).scalar_one()
        assert acc.digilocker_id_hash == "f" * 64
        assert acc.apaar_id_hash == "e" * 64
        assert acc.is_linked is True
        ev_rows = (await session.execute(select(Evidence).where(Evidence.student_id == student_id))).scalars().all()
        assert len(ev_rows) == 1
        assert ev_rows[0].id == existing_ev_id


@pytest.mark.asyncio
async def test_digilocker_api_flow(
    digilocker_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
):
    """End-to-end test of simulated DigiLocker flow in explicitly allowlisted demo mode."""
    client, factory = digilocker_client
    base = get_settings()
    monkeypatch.setattr(
        digilocker_service,
        "get_settings",
        lambda: base.model_copy(
            update={"environment": "demo", "digilocker_client_id": "TEST_DIGILOCKER_CLIENT"}
        ),
    )

    student_id = uuid.uuid4()
    async with factory() as session:
        student = Student(
            id=student_id,
            email=f"digi_student_{uuid.uuid4().hex[:6]}@example.com",
            password_hash="mockhash",
            full_name="DigiLocker Test Student",
        )
        session.add(student)
        await session.commit()

    token = create_access_token(student_id, role=Role.student.value)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Get Auth URL (local synthetic only, never live DigiLocker provider)
    auth_resp = await client.get("/digilocker/auth-url", headers=headers)
    assert auth_resp.status_code == 200
    assert auth_resp.json()["auth_url"].startswith("local-demo://digilocker/simulated-authorize?")
    assert "meripehchan.gov.in" not in auth_resp.json()["auth_url"]

    # 2. Status before linking
    status_resp = await client.get("/digilocker/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["is_linked"] is False
    assert status_resp.json()["is_simulated"] is True
    assert status_resp.json()["provider_verified"] is False

    # 3. Simulated Callback Handshake (does not persist Aadhaar/APAAR identifiers)
    cb_resp = await client.post(
        "/digilocker/callback",
        json={"code": "auth_code_mock_123", "state": "test_state", "apaar_id": "APAAR-9901-2025"},
        headers=headers,
    )
    assert cb_resp.status_code == 200
    assert cb_resp.json()["is_linked"] is True
    assert cb_resp.json()["is_simulated"] is True
    assert cb_resp.json()["provider_verified"] is False
    assert cb_resp.json()["masked_aadhaar"] is None
    async with factory() as session:
        acc = (
            await session.execute(
                select(StudentDigiLockerAccount).where(StudentDigiLockerAccount.student_id == student_id)
            )
        ).scalar_one()
        assert acc.apaar_id_hash is None

    # 4. List Documents
    docs_resp = await client.get("/digilocker/documents", headers=headers)
    assert docs_resp.status_code == 200
    docs = docs_resp.json()
    assert len(docs) >= 3
    assert docs[0]["metadata"]["signature_verified"] is False
    assert docs[0]["metadata"]["simulated"] is True
    target_doc_id = docs[0]["doc_id"]

    # 5. Import Simulated Credential (never granted cryptographic verified tier)
    import_resp = await client.post(
        "/digilocker/import",
        json={"doc_id": target_doc_id},
        headers=headers,
    )
    assert import_resp.status_code == 201
    data = import_resp.json()
    assert data["verification_tier"] == "unverified"
    assert data["signature_verified"] is False
    assert data["is_simulated"] is True
    assert data["provider_verified"] is False

    # Verify Evidence in database
    ev_id = uuid.UUID(data["evidence_id"])
    async with factory() as session:
        ev_stmt = select(Evidence).where(Evidence.id == ev_id)
        evidence = (await session.execute(ev_stmt)).scalar_one()
        assert evidence.evidence_type in (EvidenceType.certification, EvidenceType.digilocker_credential)
        assert evidence.raw_metadata["signature_verified"] is False
        assert evidence.raw_metadata["simulated"] is True
        assert evidence.raw_metadata["provider_verified"] is False

        # Verify Check reflects simulated/unverified status
        check_stmt = select(VerificationCheck).where(VerificationCheck.evidence_id == ev_id)
        check = (await session.execute(check_stmt)).scalar_one()
        assert check.check_type == "digilocker_simulated_credential"
        assert check.result == "unverified"
        assert check.details["signature_verified"] is False
        assert check.details["provider_verified"] is False

        # Downstream automated GitHub verification cannot promote simulated certification evidence
        run = await verify_github_evidence(session, ev_id)
        assert run.tier.value == "unverified"

    # 6. Unlink
    unlink_resp = await client.delete("/digilocker/unlink", headers=headers)
    assert unlink_resp.status_code == 200
    assert unlink_resp.json()["is_linked"] is False


@pytest.mark.asyncio
async def test_aadhaar_gateway_fails_closed_without_credentials_or_confirmation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify Aadhaar gateway never accepts insufficient credits, invalid OTP, or missing credentials."""
    base = get_settings()
    monkeypatch.setattr(
        aadhaar_gateway_service,
        "get_settings",
        lambda: base.model_copy(update={"sandbox_api_key": None, "sandbox_api_secret": None}),
    )
    monkeypatch.delenv("SANDBOX_API_KEY", raising=False)
    monkeypatch.delenv("SANDBOX_API_SECRET", raising=False)
    with pytest.raises(ValueError, match="not configured"):
        aadhaar_gateway_service.get_credentials()

    monkeypatch.setattr(
        aadhaar_gateway_service,
        "get_settings",
        lambda: base.model_copy(
            update={"sandbox_api_key": "test-key", "sandbox_api_secret": "test-secret"}
        ),
    )

    class _FakeResponse:
        def __init__(self, status_code: int, body: dict[str, object]) -> None:
            self.status_code = status_code
            self._body = body
            self.headers = {"content-type": "application/json"}
            self.text = str(body)

        def json(self) -> dict[str, object]:
            return self._body

    class _InsufficientCreditsClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, url: str, **_kwargs: object) -> _FakeResponse:
            if url == aadhaar_gateway_service.SANDBOX_AUTH_URL:
                return _FakeResponse(200, {"access_token": "tok-1"})
            return _FakeResponse(402, {"message": "Insufficient credits in wallet"})

    monkeypatch.setattr(aadhaar_gateway_service.httpx, "AsyncClient", _InsufficientCreditsClient)
    aadhaar_gateway_service._cached_auth = None
    with pytest.raises(ValueError, match="verification failed"):
        await aadhaar_gateway_service.verify_live_aadhaar_otp("ref-123", "123456")

    class _AmbiguousClient(_InsufficientCreditsClient):
        async def post(self, url: str, **_kwargs: object) -> _FakeResponse:
            if url == aadhaar_gateway_service.SANDBOX_AUTH_URL:
                return _FakeResponse(200, {"access_token": "tok-1"})
            return _FakeResponse(200, {"data": {"status": "PENDING", "message": "Awaiting confirmation"}})

    monkeypatch.setattr(aadhaar_gateway_service.httpx, "AsyncClient", _AmbiguousClient)
    with pytest.raises(ValueError, match="could not be confirmed"):
        await aadhaar_gateway_service.verify_live_aadhaar_otp("ref-123", "123456")

    class _FailingClient(_InsufficientCreditsClient):
        async def post(self, url: str, **_kwargs: object) -> _FakeResponse:
            if url == aadhaar_gateway_service.SANDBOX_AUTH_URL:
                return _FakeResponse(200, {"access_token": "tok-1"})
            raise httpx.ConnectError("gateway connection refused")

    monkeypatch.setattr(aadhaar_gateway_service.httpx, "AsyncClient", _FailingClient)
    with pytest.raises(ValueError, match="unavailable"):
        await aadhaar_gateway_service.verify_live_aadhaar_otp("ref-123", "123456")


@pytest.mark.asyncio
async def test_aadhaar_otp_reference_binding_and_replay_protection(
    digilocker_client: tuple[AsyncClient, async_sessionmaker[AsyncSession]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify OTP reference is bound to authenticated student + Aadhaar hash and cannot be replayed."""
    from app.api import digilocker as digilocker_api

    client, factory = digilocker_client
    async with factory() as session:
        student_a = Student(
            email=f"aadhaar_a_{uuid.uuid4().hex[:6]}@example.com",
            password_hash="mockhash",
            full_name="Student A",
        )
        student_b = Student(
            email=f"aadhaar_b_{uuid.uuid4().hex[:6]}@example.com",
            password_hash="mockhash",
            full_name="Student B",
        )
        session.add_all([student_a, student_b])
        await session.commit()

    headers_a = {"Authorization": f"Bearer {create_access_token(student_a.id, role=Role.student.value)}"}
    headers_b = {"Authorization": f"Bearer {create_access_token(student_b.id, role=Role.student.value)}"}

    async def fake_generate(aadhaar_number: str) -> dict[str, str]:
        return {
            "reference_id": f"ref-{uuid.uuid4().hex[:8]}",
            "masked_aadhaar": f"XXXX-XXXX-{aadhaar_number[-4:]}",
            "message": "OTP sent",
        }

    async def fake_verify(reference_id: str, otp: str) -> dict[str, object]:
        assert reference_id
        if otp != "654321":
            raise ValueError("Invalid OTP")
        return {
            "status": "VALID",
            "is_verified": True,
            "verification_tier": "verified",
            "confidence_multiplier": 1.0,
            "message": "Verified",
        }

    monkeypatch.setattr(aadhaar_gateway_service, "generate_live_aadhaar_otp", fake_generate)
    monkeypatch.setattr(aadhaar_gateway_service, "verify_live_aadhaar_otp", fake_verify)
    digilocker_api._local_otp_store.clear()

    gen = await client.post(
        "/digilocker/aadhaar/generate-otp",
        json={"aadhaar_number": "987654321098"},
        headers=headers_a,
    )
    assert gen.status_code == 200, gen.text
    ref_id = gen.json()["reference_id"]

    cross_user = await client.post(
        "/digilocker/aadhaar/verify-otp",
        json={"reference_id": ref_id, "otp": "654321", "aadhaar_number": "987654321098"},
        headers=headers_b,
    )
    assert cross_user.status_code == 403

    mismatch = await client.post(
        "/digilocker/aadhaar/verify-otp",
        json={"reference_id": ref_id, "otp": "654321", "aadhaar_number": "111122223333"},
        headers=headers_a,
    )
    assert mismatch.status_code == 400

    ok = await client.post(
        "/digilocker/aadhaar/verify-otp",
        json={"reference_id": ref_id, "otp": "654321"},
        headers=headers_a,
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["is_linked"] is True
    assert ok.json()["masked_aadhaar"] == "XXXX-XXXX-1098"

    replay = await client.post(
        "/digilocker/aadhaar/verify-otp",
        json={"reference_id": ref_id, "otp": "654321"},
        headers=headers_a,
    )
    assert replay.status_code == 409
