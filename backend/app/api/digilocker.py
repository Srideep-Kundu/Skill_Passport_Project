"""FastAPI router for DigiLocker Verifiable Credential integration."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.core.security import require_role
from app.models import (
    AuditLog,
    Evidence,
    EvidenceType,
    ExtractionStatus,
    Role,
    Student,
    StudentDigiLockerAccount,
    VerificationCheck,
)
from app.services.digilocker_service import (
    DIGILOCKER_UNAVAILABLE_MESSAGE,
    DigiLockerDocument,
    DigiLockerImportPayload,
    DigiLockerUnavailableError,
    generate_auth_params,
    get_available_academic_credentials,
    is_simulated_digilocker_allowed,
    sanitize_pii,
)
from app.services.extraction_service import create_extraction_job, enqueue_extraction
from app.services.rate_limit_service import enforce_rate_limit

router = APIRouter(prefix="/digilocker", tags=["digilocker"])

_OTP_CHALLENGE_TTL_SECONDS = 600
_OTP_MAX_ATTEMPTS = 3
_local_otp_store: dict[str, dict[str, object]] = {}
_local_otp_lock = asyncio.Lock()


class DigiLockerAuthResponse(BaseModel):
    auth_url: str
    state: str
    client_id: str


class DigiLockerCallbackPayload(BaseModel):
    code: str
    state: str
    aadhaar_number: str | None = None
    apaar_id: str | None = None


class DigiLockerStatusResponse(BaseModel):
    is_linked: bool
    linked_at: datetime | None = None
    last_sync_at: datetime | None = None
    masked_aadhaar: str | None = None
    available_documents_count: int = 0
    imported_credentials_count: int = 0
    is_simulated: bool = False
    provider_verified: bool = False


def format_masked_aadhaar(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) >= 4:
        return f"XXXX-XXXX-{digits[-4:]}"
    return "XXXX-XXXX-****"


class DigiLockerImportResponse(BaseModel):
    evidence_id: uuid.UUID
    title: str
    status: str
    verification_tier: str
    signature_verified: bool
    message: str
    is_simulated: bool = False
    provider_verified: bool = False


class AadhaarOtpGeneratePayload(BaseModel):
    aadhaar_number: str


class AadhaarOtpGenerateResponse(BaseModel):
    reference_id: str
    masked_aadhaar: str
    message: str


class AadhaarOtpVerifyPayload(BaseModel):
    reference_id: str
    otp: str
    aadhaar_number: str | None = None


def _challenge_key(reference_id: str) -> str:
    digest = hashlib.sha256(reference_id.strip().encode()).hexdigest()
    return f"skill-passport:aadhaar-otp:{digest}"


def _tombstone_key(reference_id: str) -> str:
    digest = hashlib.sha256(reference_id.strip().encode()).hexdigest()
    return f"skill-passport:aadhaar-otp-used:{digest}"


async def _store_otp_challenge(
    reference_id: str,
    *,
    student_id: uuid.UUID,
    aadhaar_hash: str,
    masked_aadhaar: str,
) -> None:
    payload = {
        "student_id": str(student_id),
        "aadhaar_hash": aadhaar_hash,
        "masked_aadhaar": masked_aadhaar,
        "attempts": 0,
        "expires_at": time.time() + _OTP_CHALLENGE_TTL_SECONDS,
    }
    settings = get_settings()
    if settings.redis_url:
        try:
            client = Redis.from_url(settings.redis_url, socket_connect_timeout=1.0)
            try:
                await client.set(
                    _challenge_key(reference_id),
                    json.dumps(payload),
                    ex=_OTP_CHALLENGE_TTL_SECONDS,
                )
                return
            finally:
                await client.aclose()
        except (RedisError, OSError):
            if settings.environment == "production":
                raise HTTPException(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    "Verification state store is unavailable.",
                )
    async with _local_otp_lock:
        _local_otp_store[_challenge_key(reference_id)] = payload


async def _claim_otp_challenge(
    reference_id: str,
    *,
    student_id: uuid.UUID,
    aadhaar_hash: str | None,
) -> dict[str, object]:
    """Validate ownership/identity binding and consume/claim the OTP reference atomically."""
    ref_clean = reference_id.strip()
    if not ref_clean:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "OTP reference ID is required.")
    key = _challenge_key(ref_clean)
    used_key = _tombstone_key(ref_clean)
    settings = get_settings()

    if settings.redis_url:
        client: Redis | None = None
        try:
            client = Redis.from_url(settings.redis_url, socket_connect_timeout=1.0)
            if await client.get(used_key):
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    "This OTP reference has already been verified or invalidated.",
                )
            raw = await client.get(key)
            if not raw:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    "Invalid or expired OTP reference.",
                )
            challenge = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
            if challenge.get("student_id") != str(student_id):
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    "OTP reference does not belong to the authenticated student.",
                )
            if aadhaar_hash is not None and challenge.get("aadhaar_hash") != aadhaar_hash:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    "Submitted Aadhaar number does not match the OTP request.",
                )
            lock_acquired = await client.set(f"{key}:lock", "1", ex=30, nx=True)
            if not lock_acquired:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    "OTP verification is already in progress for this reference.",
                )
            return challenge
        except HTTPException:
            raise
        except (RedisError, OSError):
            if settings.environment == "production":
                raise HTTPException(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    "Verification state store is unavailable.",
                )
        finally:
            if client is not None:
                try:
                    await client.aclose()
                except (RedisError, OSError):
                    pass

    async with _local_otp_lock:
        if used_key in _local_otp_store:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "This OTP reference has already been verified or invalidated.",
            )
        challenge = _local_otp_store.get(key)
        if not isinstance(challenge, dict) or float(challenge.get("expires_at", 0)) < time.time():
            _local_otp_store.pop(key, None)
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Invalid or expired OTP reference.",
            )
        if challenge.get("student_id") != str(student_id):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "OTP reference does not belong to the authenticated student.",
            )
        if aadhaar_hash is not None and challenge.get("aadhaar_hash") != aadhaar_hash:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "Submitted Aadhaar number does not match the OTP request.",
            )
        if challenge.get("in_flight"):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "OTP verification is already in progress for this reference.",
            )
        challenge["in_flight"] = True
        return dict(challenge)


async def _finalize_otp_challenge(reference_id: str, *, succeeded: bool) -> None:
    ref_clean = reference_id.strip()
    key = _challenge_key(ref_clean)
    used_key = _tombstone_key(ref_clean)
    settings = get_settings()

    if settings.redis_url:
        client: Redis | None = None
        try:
            client = Redis.from_url(settings.redis_url, socket_connect_timeout=1.0)
            await client.delete(f"{key}:lock")
            if succeeded:
                await client.delete(key)
                await client.set(used_key, "1", ex=_OTP_CHALLENGE_TTL_SECONDS)
            else:
                raw = await client.get(key)
                if raw:
                    challenge = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
                    attempts = int(challenge.get("attempts", 0)) + 1
                    if attempts >= _OTP_MAX_ATTEMPTS:
                        await client.delete(key)
                        await client.set(used_key, "1", ex=_OTP_CHALLENGE_TTL_SECONDS)
                    else:
                        challenge["attempts"] = attempts
                        await client.set(key, json.dumps(challenge), ex=_OTP_CHALLENGE_TTL_SECONDS)
            return
        except (RedisError, OSError):
            pass
        finally:
            if client is not None:
                try:
                    await client.aclose()
                except (RedisError, OSError):
                    pass

    async with _local_otp_lock:
        challenge = _local_otp_store.get(key)
        if succeeded:
            _local_otp_store.pop(key, None)
            _local_otp_store[used_key] = {"consumed": True, "expires_at": time.time() + _OTP_CHALLENGE_TTL_SECONDS}
        elif isinstance(challenge, dict):
            challenge["in_flight"] = False
            attempts = int(challenge.get("attempts", 0)) + 1
            if attempts >= _OTP_MAX_ATTEMPTS:
                _local_otp_store.pop(key, None)
                _local_otp_store[used_key] = {"consumed": True, "expires_at": time.time() + _OTP_CHALLENGE_TTL_SECONDS}
            else:
                challenge["attempts"] = attempts


StudentDep = Annotated[Student, Depends(require_role(Role.student.value))]
SessionDep = Annotated[AsyncSession, Depends(get_session)]


@router.post("/aadhaar/generate-otp", response_model=AadhaarOtpGenerateResponse)
async def generate_aadhaar_otp(
    payload: AadhaarOtpGeneratePayload,
    current_student: StudentDep,
) -> AadhaarOtpGenerateResponse:
    """Trigger real-time UIDAI SMS OTP to student's mobile via Sandbox gateway."""
    await enforce_rate_limit(
        "verification",
        str(current_student.id),
        get_settings().verification_rate_limit_per_minute,
    )
    clean_digits = re.sub(r"\D", "", payload.aadhaar_number)
    if len(clean_digits) != 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Aadhaar Number must be exactly 12 digits.",
        )
    try:
        from app.services.aadhaar_gateway_service import generate_live_aadhaar_otp
        result = await generate_live_aadhaar_otp(clean_digits)
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    reference_id = str(result["reference_id"])
    aadhaar_hash = hashlib.sha256(clean_digits.encode()).hexdigest()
    await _store_otp_challenge(
        reference_id,
        student_id=current_student.id,
        aadhaar_hash=aadhaar_hash,
        masked_aadhaar=str(result["masked_aadhaar"]),
    )
    return AadhaarOtpGenerateResponse(
        reference_id=reference_id,
        masked_aadhaar=str(result["masked_aadhaar"]),
        message=str(result["message"]),
    )


@router.post("/aadhaar/verify-otp", response_model=DigiLockerStatusResponse)
async def verify_aadhaar_otp(
    payload: AadhaarOtpVerifyPayload,
    current_student: StudentDep,
    session: SessionDep,
) -> DigiLockerStatusResponse:
    """Verify live SMS OTP with UIDAI and link student DigiLocker account."""
    await enforce_rate_limit(
        "verification",
        str(current_student.id),
        get_settings().verification_rate_limit_per_minute,
    )
    submitted_hash: str | None = None
    if payload.aadhaar_number is not None:
        submitted_digits = re.sub(r"\D", "", payload.aadhaar_number)
        if len(submitted_digits) != 12:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Aadhaar Number must be exactly 12 digits.",
            )
        submitted_hash = hashlib.sha256(submitted_digits.encode()).hexdigest()

    challenge = await _claim_otp_challenge(
        payload.reference_id,
        student_id=current_student.id,
        aadhaar_hash=submitted_hash,
    )
    succeeded = False
    try:
        from app.services.aadhaar_gateway_service import verify_live_aadhaar_otp
        verify_res = await verify_live_aadhaar_otp(payload.reference_id, payload.otp)
        if not verify_res.get("is_verified"):
            raise ValueError("Aadhaar OTP verification could not be confirmed.")
        succeeded = True
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    finally:
        await _finalize_otp_challenge(payload.reference_id, succeeded=succeeded)

    aadhaar_hash = str(challenge["aadhaar_hash"])
    masked = str(challenge["masked_aadhaar"])
    id_hash = hashlib.sha256(f"AADHAAR-UIDAI-{current_student.id}-{aadhaar_hash}".encode()).hexdigest()

    stmt = select(StudentDigiLockerAccount).where(StudentDigiLockerAccount.student_id == current_student.id)
    account = (await session.execute(stmt)).scalar_one_or_none()

    now = datetime.now(UTC)
    if account:
        account.is_linked = True
        account.digilocker_id_hash = id_hash
        account.apaar_id_hash = aadhaar_hash
        account.last_sync_at = now
    else:
        account = StudentDigiLockerAccount(
            student_id=current_student.id,
            digilocker_id_hash=id_hash,
            apaar_id_hash=aadhaar_hash,
            is_linked=True,
            linked_at=now,
            last_sync_at=now,
        )
        session.add(account)

    session.add(
        AuditLog(
            actor_id=current_student.id,
            action="aadhaar_live_otp_verified",
            entity_type="student_digilocker_account",
            entity_id=current_student.id,
            details={"is_linked": True, "masked": masked, "provider": "sandbox_uidai"},
        )
    )
    await session.commit()

    docs = get_available_academic_credentials()
    return DigiLockerStatusResponse(
        is_linked=True,
        linked_at=account.linked_at,
        last_sync_at=now,
        masked_aadhaar=masked,
        available_documents_count=len(docs),
        imported_credentials_count=0,
    )


@router.get("/auth-url", response_model=DigiLockerAuthResponse)
async def get_digilocker_auth_url(
    current_student: StudentDep,
    redirect_uri: Annotated[str, Query()] = "http://localhost:5173/dashboard?tab=evidence",
) -> DigiLockerAuthResponse:
    """Generate simulated DigiLocker OAuth 2.0 authentication link in allowlisted environments."""
    del current_student
    if not is_simulated_digilocker_allowed():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=DIGILOCKER_UNAVAILABLE_MESSAGE,
        )
    try:
        params = generate_auth_params(redirect_uri)
    except DigiLockerUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=DIGILOCKER_UNAVAILABLE_MESSAGE,
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return DigiLockerAuthResponse(**params)


@router.post("/callback", response_model=DigiLockerStatusResponse)
async def handle_digilocker_callback(
    payload: DigiLockerCallbackPayload,
    current_student: StudentDep,
    session: SessionDep,
) -> DigiLockerStatusResponse:
    """Simulate DigiLocker identity linkage only in explicitly allowlisted demo/test environments.

    Does not collect or persist genuine Aadhaar/APAAR identifiers and refuses to
    overwrite an existing identity verification record.
    """
    if not is_simulated_digilocker_allowed():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=DIGILOCKER_UNAVAILABLE_MESSAGE,
        )
    del payload  # Never persist caller-supplied OAuth codes, Aadhaar, or APAAR numbers.

    stmt = select(StudentDigiLockerAccount).where(StudentDigiLockerAccount.student_id == current_student.id)
    account = (await session.execute(stmt)).scalar_one_or_none()
    if account is not None and (account.apaar_id_hash is not None or account.is_linked):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Existing identity verification record cannot be overwritten by simulated DigiLocker linkage.",
        )

    id_hash = hashlib.sha256(f"SIMULATED-DIGILOCKER-{current_student.id}".encode()).hexdigest()
    now = datetime.now(UTC)
    if account:
        account.is_linked = True
        account.digilocker_id_hash = id_hash
        account.last_sync_at = now
    else:
        account = StudentDigiLockerAccount(
            student_id=current_student.id,
            digilocker_id_hash=id_hash,
            apaar_id_hash=None,
            is_linked=True,
            linked_at=now,
            last_sync_at=now,
        )
        session.add(account)

    session.add(
        AuditLog(
            actor_id=current_student.id,
            action="digilocker_account_linked",
            entity_type="student_digilocker_account",
            entity_id=current_student.id,
            details={
                "is_linked": True,
                "has_aadhaar": False,
                "masked": None,
                "simulated": True,
                "provider_verified": False,
            },
        )
    )
    await session.commit()

    docs = get_available_academic_credentials()
    return DigiLockerStatusResponse(
        is_linked=True,
        linked_at=account.linked_at,
        last_sync_at=now,
        masked_aadhaar=None,
        available_documents_count=len(docs),
        imported_credentials_count=0,
        is_simulated=True,
        provider_verified=False,
    )


@router.get("/status", response_model=DigiLockerStatusResponse)
async def get_digilocker_status(
    current_student: StudentDep,
    session: SessionDep,
) -> DigiLockerStatusResponse:
    """Retrieve DigiLocker connection status and sync stats."""
    stmt = select(StudentDigiLockerAccount).where(StudentDigiLockerAccount.student_id == current_student.id)
    account = (await session.execute(stmt)).scalar_one_or_none()

    ev_stmt = select(func.count(Evidence.id)).where(
        Evidence.student_id == current_student.id,
        Evidence.external_url.like("in.gov.digilocker%"),
    )
    imported_count = (await session.execute(ev_stmt)).scalar() or 0
    docs = get_available_academic_credentials()
    simulated_mode = is_simulated_digilocker_allowed()

    if not account or not account.is_linked:
        return DigiLockerStatusResponse(
            is_linked=False,
            available_documents_count=len(docs),
            imported_credentials_count=imported_count,
            is_simulated=simulated_mode,
            provider_verified=False,
        )

    masked = "XXXX-XXXX-****" if account.apaar_id_hash else None
    return DigiLockerStatusResponse(
        is_linked=True,
        linked_at=account.linked_at,
        last_sync_at=account.last_sync_at,
        masked_aadhaar=masked,
        available_documents_count=len(docs),
        imported_credentials_count=imported_count,
        is_simulated=simulated_mode,
        provider_verified=False,
    )


@router.get("/documents", response_model=list[DigiLockerDocument])
async def list_digilocker_documents(
    current_student: StudentDep,
) -> list[DigiLockerDocument]:
    """List simulated academic credentials only in allowlisted demo/test environments."""
    del current_student
    return get_available_academic_credentials()


@router.post("/import", response_model=DigiLockerImportResponse, status_code=status.HTTP_201_CREATED)
async def import_digilocker_credential(
    payload: DigiLockerImportPayload,
    current_student: StudentDep,
    session: SessionDep,
) -> DigiLockerImportResponse:
    """Import a simulated academic document in allowlisted demo/test environments only."""
    if not is_simulated_digilocker_allowed():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=DIGILOCKER_UNAVAILABLE_MESSAGE,
        )
    docs = get_available_academic_credentials()
    target_doc = next((d for d in docs if d.doc_id == payload.doc_id), None)
    if not target_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DigiLocker document '{payload.doc_id}' not found.",
        )

    clean_text = sanitize_pii(target_doc.sample_preview)
    raw_metadata = {
        **target_doc.metadata.model_dump(),
        "signature_verified": False,
        "simulated": True,
        "provider_verified": False,
        "verification_source": "simulated_demo",
    }

    evidence = Evidence(
        student_id=current_student.id,
        title=payload.custom_title or target_doc.title,
        evidence_type=EvidenceType.certification,
        description=clean_text,
        external_url=target_doc.issuer_id,
        extraction_status=ExtractionStatus.pending_extraction,
        raw_metadata=raw_metadata,
    )
    session.add(evidence)
    await session.flush()

    check = VerificationCheck(
        evidence_id=evidence.id,
        check_type="digilocker_simulated_credential",
        result="unverified",
        details={
            "issuer": target_doc.issuer_name,
            "cert_sha256": target_doc.metadata.cert_sha256,
            "signature_verified": False,
            "verification_tier": "unverified",
            "simulated": True,
            "provider_verified": False,
        },
    )
    session.add(check)

    await create_extraction_job(session, evidence)
    await session.commit()

    await enqueue_extraction(session, evidence.id)

    session.add(
        AuditLog(
            actor_id=current_student.id,
            action="digilocker_credential_imported",
            entity_type="evidence",
            entity_id=evidence.id,
            details={
                "doc_id": target_doc.doc_id,
                "issuer": target_doc.issuer_name,
                "verification_tier": "unverified",
                "simulated": True,
                "provider_verified": False,
            },
        )
    )
    await session.commit()

    return DigiLockerImportResponse(
        evidence_id=evidence.id,
        title=evidence.title,
        status="pending_extraction",
        verification_tier="unverified",
        signature_verified=False,
        is_simulated=True,
        provider_verified=False,
        message="Simulated DigiLocker document imported for demonstration only (unverified; not cryptographically verified). Skill extraction queued.",
    )


@router.delete("/unlink", response_model=DigiLockerStatusResponse)
async def unlink_digilocker(
    current_student: StudentDep,
    session: SessionDep,
) -> DigiLockerStatusResponse:
    """Unlink student's DigiLocker connection."""
    stmt = select(StudentDigiLockerAccount).where(StudentDigiLockerAccount.student_id == current_student.id)
    account = (await session.execute(stmt)).scalar_one_or_none()
    if account:
        account.is_linked = False
        await session.commit()

    return await get_digilocker_status(current_student=current_student, session=session)
