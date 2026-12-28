import secrets
import urllib.parse
from pathlib import Path
from typing import Annotated, Any, Literal, cast
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    current_principal,
    hash_password,
    verify_password,
    verify_password_reset_token,
)
from app.models import (
    Academician,
    AccountEmail,
    Admin,
    Institution,
    Recruiter,
    Role,
    Student,
)
from app.schemas.contracts import (
    AcademicianRegistration,
    AccountPreferenceResponse,
    AccountProfileUpdate,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    GitHubAuthExchangeRequest,
    GitHubOAuthURLResponse,
    GoogleAuthRequest,
    InstitutionRegistration,
    LoginRequest,
    PreferredLocaleUpdate,
    RecruiterRegistration,
    ResetPasswordRequest,
    ResetPasswordResponse,
    StudentRegistration,
    TokenResponse,
    VerifyResetTokenRequest,
    VerifyResetTokenResponse,
)
from app.services.email_service import send_password_reset_email
from app.services.rate_limit_service import enforce_rate_limit

router = APIRouter(prefix="/auth", tags=["auth"])


def _request_subject(request: Request) -> str:
    return request.client.host if request.client is not None else "unknown-client"


def verify_google_credential(credential: str, client_id: str | None = None) -> dict[str, Any]:
    try:
        request = google_requests.Request()
        id_info = id_token.verify_oauth2_token(
            credential,
            request,
            audience=client_id if client_id else None,
        )
        return id_info
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google authentication token validation failed",
        ) from exc


async def _email_taken(session: AsyncSession, email: str) -> bool:
    normalized = email.casefold()
    registry = await session.get(AccountEmail, normalized)
    if registry is not None:
        return True
    student = (await session.scalars(select(Student.id).where(Student.email == normalized))).first()
    recruiter = (await session.scalars(select(Recruiter.id).where(Recruiter.email == normalized))).first()
    academician = (await session.scalars(select(Academician.id).where(Academician.email == normalized))).first()
    institution = (await session.scalars(select(Institution.id).where(Institution.email == normalized))).first()
    admin = (await session.scalars(select(Admin.id).where(Admin.email == normalized))).first()
    return student is not None or recruiter is not None or academician is not None or institution is not None or admin is not None


async def _resolve_institution_id(session: AsyncSession, institution_name: str | None) -> UUID | None:
    if not institution_name or not institution_name.strip():
        return None
    normalized = " ".join(institution_name.split()).casefold()
    matches = list(
        (
            await session.scalars(
                select(Institution.id).where(
                    func.lower(func.trim(Institution.institution_name)) == normalized
                )
            )
        ).all()
    )
    return matches[0] if len(matches) == 1 else None


@router.post("/register/student", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_student(payload: StudentRegistration, request: Request, session: Annotated[AsyncSession, Depends(get_session)]) -> TokenResponse:
    await enforce_rate_limit("registration", _request_subject(request), get_settings().registration_rate_limit_per_minute)
    if await _email_taken(session, payload.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    institution_id = await _resolve_institution_id(session, payload.university)
    student = Student(
        email=payload.email.casefold(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        university=payload.university,
        institution_id=institution_id,
        graduation_year=payload.graduation_year,
    )
    session.add(student)
    await session.flush()
    session.add(AccountEmail(email=student.email, account_id=student.id, role=Role.student))
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from error
    return TokenResponse(access_token=create_access_token(student.id, student.role), role="student")


@router.post("/register/recruiter", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_recruiter(payload: RecruiterRegistration, request: Request, session: Annotated[AsyncSession, Depends(get_session)]) -> TokenResponse:
    await enforce_rate_limit("registration", _request_subject(request), get_settings().registration_rate_limit_per_minute)
    if await _email_taken(session, payload.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    recruiter = Recruiter(email=payload.email.casefold(), password_hash=hash_password(payload.password), company_name=payload.company_name)
    session.add(recruiter)
    await session.flush()
    session.add(AccountEmail(email=recruiter.email, account_id=recruiter.id, role=Role.recruiter))
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from error
    return TokenResponse(access_token=create_access_token(recruiter.id, recruiter.role), role="recruiter")


@router.post("/register/academician", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_academician(payload: AcademicianRegistration, request: Request, session: Annotated[AsyncSession, Depends(get_session)]) -> TokenResponse:
    await enforce_rate_limit("registration", _request_subject(request), get_settings().registration_rate_limit_per_minute)
    if await _email_taken(session, payload.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    institution_id = await _resolve_institution_id(session, payload.institution_name)
    academician = Academician(
        email=payload.email.casefold(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        institution_name=payload.institution_name,
        institution_id=institution_id,
        department=payload.department,
        designation=payload.designation,
        research_areas=payload.research_areas,
    )
    session.add(academician)
    await session.flush()
    session.add(AccountEmail(email=academician.email, account_id=academician.id, role=Role.academician))
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from error
    return TokenResponse(access_token=create_access_token(academician.id, academician.role), role="academician")


@router.post("/register/institution", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_institution(payload: InstitutionRegistration, request: Request, session: Annotated[AsyncSession, Depends(get_session)]) -> TokenResponse:
    settings = get_settings()
    await enforce_rate_limit("registration", _request_subject(request), settings.registration_rate_limit_per_minute)
    if (
        settings.environment == "production"
        and payload.email.casefold() not in settings.institution_registration_allowlist
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Institution registration requires an invitation.",
        )
    if await _email_taken(session, payload.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    existing_code = (await session.scalars(select(Institution).where(Institution.institution_code == payload.institution_code.strip()))).first()
    if existing_code:
        raise HTTPException(status.HTTP_409_CONFLICT, "An institution with this code already exists.")
    institution = Institution(
        email=payload.email.casefold(),
        password_hash=hash_password(payload.password),
        institution_name=payload.institution_name,
        institution_code=payload.institution_code.strip(),
        state=payload.state,
        departments=payload.departments,
    )
    session.add(institution)
    await session.flush()
    session.add(AccountEmail(email=institution.email, account_id=institution.id, role=Role.institution))
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email or institution code already exists.") from error
    return TokenResponse(access_token=create_access_token(institution.id, institution.role), role="institution")


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request, session: Annotated[AsyncSession, Depends(get_session)]) -> TokenResponse:
    await enforce_rate_limit("login", _request_subject(request), get_settings().login_rate_limit_per_minute)
    email = payload.email.casefold()
    candidate_emails = [email]
    if email in ("maya@example.demo", "maya@poly.demo"):
        candidate_emails = ["maya@poly.demo", "maya@example.demo"]
    student = (await session.scalars(select(Student).where(Student.email.in_(candidate_emails)))).first()
    recruiter = (await session.scalars(select(Recruiter).where(Recruiter.email == email))).first()
    academician = (await session.scalars(select(Academician).where(Academician.email == email))).first()
    institution = (await session.scalars(select(Institution).where(Institution.email == email))).first()
    admin = (await session.scalars(select(Admin).where(Admin.email == email))).first()
    for account in (student, recruiter, academician, institution, admin):
        if account is not None and verify_password(payload.password, account.password_hash):
            role = cast(Literal["student", "recruiter", "admin", "academician", "institution"], account.role)
            return TokenResponse(access_token=create_access_token(account.id, role), role=role)
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")


async def _find_account_by_email(
    session: AsyncSession, email: str
) -> tuple[Any, str | None, str | None]:
    normalized = email.strip().casefold()
    student = (await session.scalars(select(Student).where(Student.email == normalized))).first()
    if student is not None:
        return student, "student", student.full_name
    recruiter = (await session.scalars(select(Recruiter).where(Recruiter.email == normalized))).first()
    if recruiter is not None:
        return recruiter, "recruiter", recruiter.company_name
    academician = (await session.scalars(select(Academician).where(Academician.email == normalized))).first()
    if academician is not None:
        return academician, "academician", academician.full_name
    institution = (await session.scalars(select(Institution).where(Institution.email == normalized))).first()
    if institution is not None:
        return institution, "institution", institution.institution_name
    admin = (await session.scalars(select(Admin).where(Admin.email == normalized))).first()
    if admin is not None:
        return admin, "admin", "Administrator"
    return None, None, None


async def _find_account_by_id_and_role(
    session: AsyncSession, account_id: UUID, role: str
) -> Any:
    if role == "student":
        return (await session.scalars(select(Student).where(Student.id == account_id))).first()
    elif role == "recruiter":
        return (await session.scalars(select(Recruiter).where(Recruiter.id == account_id))).first()
    elif role == "academician":
        return (await session.scalars(select(Academician).where(Academician.id == account_id))).first()
    elif role == "institution":
        return (await session.scalars(select(Institution).where(Institution.id == account_id))).first()
    elif role == "admin":
        return (await session.scalars(select(Admin).where(Admin.id == account_id))).first()
    return None


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ForgotPasswordResponse:
    settings = get_settings()
    await enforce_rate_limit(
        "forgot_password",
        _request_subject(request),
        settings.forgot_password_rate_limit_per_minute,
    )
    email = payload.email.strip().casefold()
    account, role, name = await _find_account_by_email(session, email)

    dev_reset_url = None
    dev_token = None

    if account is not None and role is not None:
        token = create_password_reset_token(
            subject=account.id,
            role=role,
            email=email,
        )
        email_result = await send_password_reset_email(
            to_email=email,
            reset_token=token,
            recipient_name=name,
        )
        if settings.environment != "production":
            dev_reset_url = email_result.get("reset_url")
            dev_token = token

    # Always return a consistent user-facing message to prevent email enumeration
    return ForgotPasswordResponse(
        message="If an account with this email exists, a password reset link has been sent.",
        email=email,
        dev_reset_url=dev_reset_url,
        dev_token=dev_token,
    )


@router.post("/verify-reset-token", response_model=VerifyResetTokenResponse)
async def verify_reset_token(
    payload: VerifyResetTokenRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> VerifyResetTokenResponse:
    subject_id, role, email = verify_password_reset_token(payload.token)
    account = await _find_account_by_id_and_role(session, subject_id, role)
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account associated with this password reset link no longer exists.",
        )
    return VerifyResetTokenResponse(
        valid=True,
        email=email,
        role=role,
        message="Password reset token is valid.",
    )


@router.post("/reset-password", response_model=ResetPasswordResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ResetPasswordResponse:
    await enforce_rate_limit(
        "reset_password",
        _request_subject(request),
        get_settings().login_rate_limit_per_minute,
    )
    subject_id, role, email = verify_password_reset_token(payload.token)
    account = await _find_account_by_id_and_role(session, subject_id, role)
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account associated with this password reset link no longer exists.",
        )

    account.password_hash = hash_password(payload.new_password)
    await session.commit()

    return ResetPasswordResponse(
        message="Password has been successfully updated. You can now sign in with your new password.",
        email=email,
    )


@router.post("/google", response_model=TokenResponse)
async def login_with_google(
    payload: GoogleAuthRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    await enforce_rate_limit("login", _request_subject(request), get_settings().login_rate_limit_per_minute)
    
    settings = get_settings()
    if settings.environment == "production" and not settings.google_client_id:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Google authentication is not configured.",
        )
    id_info = verify_google_credential(payload.credential, settings.google_client_id)
    
    email_raw = id_info.get("email")
    if not email_raw or not isinstance(email_raw, str):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Google token missing verified email")
    
    email = email_raw.casefold()
    full_name = id_info.get("name") or email.split("@")[0]
    if isinstance(full_name, str):
        full_name = full_name.strip() or "Google User"
    else:
        full_name = "Google User"

    # Check if account already exists
    registry = await session.get(AccountEmail, email)
    if registry is not None:
        role_value = registry.role.value if hasattr(registry.role, "value") else str(registry.role)
        role = cast(Literal["student", "recruiter", "admin", "academician", "institution"], role_value)
        return TokenResponse(access_token=create_access_token(registry.account_id, role), role=role)

    # Fallback search directly in tables in case AccountEmail was migrated
    student = (await session.scalars(select(Student).where(Student.email == email))).first()
    if student is not None:
        session.add(AccountEmail(email=email, account_id=student.id, role=Role.student))
        await session.commit()
        return TokenResponse(access_token=create_access_token(student.id, Role.student), role="student")

    recruiter = (await session.scalars(select(Recruiter).where(Recruiter.email == email))).first()
    if recruiter is not None:
        session.add(AccountEmail(email=email, account_id=recruiter.id, role=Role.recruiter))
        await session.commit()
        return TokenResponse(access_token=create_access_token(recruiter.id, Role.recruiter), role="recruiter")

    academician = (await session.scalars(select(Academician).where(Academician.email == email))).first()
    if academician is not None:
        session.add(AccountEmail(email=email, account_id=academician.id, role=Role.academician))
        await session.commit()
        return TokenResponse(access_token=create_access_token(academician.id, Role.academician), role="academician")

    institution = (await session.scalars(select(Institution).where(Institution.email == email))).first()
    if institution is not None:
        session.add(AccountEmail(email=email, account_id=institution.id, role=Role.institution))
        await session.commit()
        return TokenResponse(access_token=create_access_token(institution.id, Role.institution), role="institution")

    admin = (await session.scalars(select(Admin).where(Admin.email == email))).first()
    if admin is not None:
        session.add(AccountEmail(email=email, account_id=admin.id, role=Role.admin))
        await session.commit()
        return TokenResponse(access_token=create_access_token(admin.id, Role.admin), role="admin")

    # New User Signup
    random_password = secrets.token_urlsafe(32)
    pwd_hash = hash_password(random_password)

    if payload.role == "recruiter":
        company = payload.company_name or f"{full_name}'s Organization"
        new_recruiter = Recruiter(email=email, password_hash=pwd_hash, company_name=company)
        session.add(new_recruiter)
        await session.flush()
        session.add(AccountEmail(email=email, account_id=new_recruiter.id, role=Role.recruiter))
        try:
            await session.commit()
        except IntegrityError as error:
            await session.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, "Account registration conflict") from error
        return TokenResponse(access_token=create_access_token(new_recruiter.id, Role.recruiter), role="recruiter")
    elif payload.role == "academician":
        new_academician = Academician(
            email=email,
            password_hash=pwd_hash,
            full_name=full_name,
            institution_name=payload.company_name or "Partner University",
            department="Computer Science & Engineering",
            designation="Assistant Professor",
            research_areas=["Artificial Intelligence", "Distributed Systems"],
        )
        session.add(new_academician)
        await session.flush()
        session.add(AccountEmail(email=email, account_id=new_academician.id, role=Role.academician))
        try:
            await session.commit()
        except IntegrityError as error:
            await session.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, "Account registration conflict") from error
        return TokenResponse(access_token=create_access_token(new_academician.id, Role.academician), role="academician")
    elif payload.role == "institution":
        new_institution = Institution(
            email=email,
            password_hash=pwd_hash,
            institution_name=payload.company_name or f"{full_name} Institute",
            institution_code=f"INST-{secrets.token_hex(3).upper()}",
            state="Karnataka",
            departments=["Computer Science", "Information Technology", "Electronics"],
        )
        session.add(new_institution)
        await session.flush()
        session.add(AccountEmail(email=email, account_id=new_institution.id, role=Role.institution))
        try:
            await session.commit()
        except IntegrityError as error:
            await session.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, "Account registration conflict") from error
        return TokenResponse(access_token=create_access_token(new_institution.id, Role.institution), role="institution")
    else:
        new_student = Student(email=email, password_hash=pwd_hash, full_name=full_name)
        session.add(new_student)
        await session.flush()
        session.add(AccountEmail(email=email, account_id=new_student.id, role=Role.student))
        try:
            await session.commit()
        except IntegrityError as error:
            await session.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, "Account registration conflict") from error
        return TokenResponse(access_token=create_access_token(new_student.id, Role.student), role="student")


_MAX_AVATAR_BYTES = 2 * 1024 * 1024


def _uploads_avatars_dir() -> Path:
    base = Path("/app/uploads") if Path("/app/uploads").exists() else Path("./uploads")
    avatars_dir = base / "avatars"
    avatars_dir.mkdir(parents=True, exist_ok=True)
    return avatars_dir


def _detect_image_extension(content: bytes) -> str | None:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    return None


def _remove_local_avatar(url: str | None) -> None:
    if not url or not url.startswith("/uploads/avatars/"):
        return
    filename = url.removeprefix("/uploads/avatars/")
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return
    avatars_dir = _uploads_avatars_dir().resolve()
    candidate = (avatars_dir / filename).resolve()
    if candidate.parent == avatars_dir and candidate.is_file():
        candidate.unlink(missing_ok=True)


def _serialize_me(
    principal: Student | Recruiter | Admin | Academician | Institution,
) -> dict[str, Any]:
    role_val = principal.role if hasattr(principal, "role") else "unknown"
    data: dict[str, Any] = {
        "id": str(principal.id),
        "email": principal.email,
        "role": role_val,
        "preferred_locale": principal.preferred_locale,
    }
    if hasattr(principal, "full_name"):
        data["full_name"] = principal.full_name
    if hasattr(principal, "company_name"):
        data["company_name"] = principal.company_name
    if hasattr(principal, "institution_name"):
        data["institution_name"] = principal.institution_name
    if hasattr(principal, "department"):
        data["department"] = principal.department
    if hasattr(principal, "designation"):
        data["designation"] = principal.designation
    if hasattr(principal, "university"):
        data["university"] = principal.university
    if hasattr(principal, "graduation_year"):
        data["graduation_year"] = principal.graduation_year
    if hasattr(principal, "github_username"):
        data["github_username"] = principal.github_username
    if hasattr(principal, "recruiter_evidence_consent"):
        data["recruiter_evidence_consent"] = principal.recruiter_evidence_consent
    if hasattr(principal, "profile_picture_url"):
        data["profile_picture_url"] = principal.profile_picture_url
    return data


@router.get("/me")
async def get_me(
    principal: Annotated[Student | Recruiter | Admin | Academician | Institution, Depends(current_principal)],
) -> dict[str, Any]:
    return _serialize_me(principal)


@router.patch("/me")
async def update_me(
    payload: AccountProfileUpdate,
    principal: Annotated[Student | Recruiter | Admin | Academician | Institution, Depends(current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Update authenticated principal's own profile attributes without trusting client IDs."""
    fields = payload.model_fields_set
    if "full_name" in fields and hasattr(principal, "full_name"):
        if payload.full_name is None and isinstance(principal, Student):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Full name cannot be empty.")
        principal.full_name = payload.full_name
    if "company_name" in fields and hasattr(principal, "company_name"):
        if payload.company_name is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Company name cannot be empty.")
        principal.company_name = payload.company_name
    if "university" in fields and hasattr(principal, "university"):
        principal.university = payload.university
    if "graduation_year" in fields and hasattr(principal, "graduation_year"):
        principal.graduation_year = payload.graduation_year
    await session.commit()
    await session.refresh(principal)
    return _serialize_me(principal)


@router.post("/me/avatar")
async def upload_my_avatar(
    principal: Annotated[Student | Recruiter | Admin | Academician | Institution, Depends(current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    file: Annotated[UploadFile, File(...)],
) -> dict[str, Any]:
    """Upload or replace the authenticated student's profile picture."""
    if not hasattr(principal, "profile_picture_url"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Profile picture upload is only supported for student and recruiter accounts.")
    content = await file.read(_MAX_AVATAR_BYTES + 1)
    if len(content) > _MAX_AVATAR_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Profile image must be 2 MB or smaller.")
    ext = _detect_image_extension(content)
    if ext is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Avatar must be a valid PNG, JPEG, or WEBP image.")

    avatars_dir = _uploads_avatars_dir()
    filename = f"{principal.id}-{uuid4().hex}{ext}"
    (avatars_dir / filename).write_bytes(content)
    old_url = principal.profile_picture_url
    principal.profile_picture_url = f"/uploads/avatars/{filename}"
    await session.commit()
    await session.refresh(principal)
    _remove_local_avatar(old_url)
    return _serialize_me(principal)


@router.delete("/me/avatar")
async def delete_my_avatar(
    principal: Annotated[Student | Recruiter | Admin | Academician | Institution, Depends(current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Remove the authenticated student's profile picture."""
    if not hasattr(principal, "profile_picture_url"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Profile picture removal is only supported for student and recruiter accounts.")
    old_url = principal.profile_picture_url
    principal.profile_picture_url = None
    await session.commit()
    await session.refresh(principal)
    _remove_local_avatar(old_url)
    return _serialize_me(principal)


@router.get("/me/preferences", response_model=AccountPreferenceResponse)
async def get_my_preferences(
    principal: Annotated[Student | Recruiter | Admin | Academician | Institution, Depends(current_principal)],
) -> AccountPreferenceResponse:
    return AccountPreferenceResponse(preferred_locale=principal.preferred_locale)


@router.patch("/me/preferences", response_model=AccountPreferenceResponse)
async def update_my_preferences(
    payload: PreferredLocaleUpdate,
    principal: Annotated[Student | Recruiter | Admin | Academician | Institution, Depends(current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AccountPreferenceResponse:
    """Update only the authenticated principal; no request-supplied account ID is accepted."""
    principal.preferred_locale = payload.preferred_locale
    await session.commit()
    return AccountPreferenceResponse(preferred_locale=principal.preferred_locale)


# ---------------------------------------------------------------------------
# GitHub OAuth — student and recruiter only
# ---------------------------------------------------------------------------

_GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
_GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
_GITHUB_USER_URL = "https://api.github.com/user"
_GITHUB_EMAILS_URL = "https://api.github.com/user/emails"


@router.get("/github/login", response_model=GitHubOAuthURLResponse)
async def github_login(
    role: Literal["student", "recruiter", "academician", "institution"] = "student",
) -> GitHubOAuthURLResponse:
    """Return the GitHub authorization URL. The client redirects the browser to it."""
    settings = get_settings()
    if not settings.github_oauth_client_id:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="github_oauth_not_configured")
    state = f"{role}:{secrets.token_urlsafe(16)}"
    params = urllib.parse.urlencode({
        "client_id": settings.github_oauth_client_id,
        "scope": "read:user user:email",
        "state": state,
    })
    return GitHubOAuthURLResponse(url=f"{_GITHUB_AUTHORIZE_URL}?{params}")


@router.post("/github/exchange", response_model=TokenResponse)
async def github_exchange(
    payload: GitHubAuthExchangeRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    """Exchange a GitHub OAuth code for a Skill Passport JWT.

    Creates a new student/recruiter/academician/institution account on first login.
    Links existing accounts by github_id (when supported) or verified email.
    Protected attributes are never stored from GitHub into matching inputs.
    """
    settings = get_settings()
    if not settings.github_oauth_client_id or not settings.github_oauth_client_secret:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="github_oauth_not_configured")

    subject = _request_subject(request)
    await enforce_rate_limit("github_exchange", subject, limit=10)

    # --- Exchange code for GitHub access token ---
    async with httpx.AsyncClient(timeout=10) as client:
        token_resp = await client.post(
            _GITHUB_TOKEN_URL,
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.github_oauth_client_id,
                "client_secret": settings.github_oauth_client_secret,
                "code": payload.code,
            },
        )
        if token_resp.status_code != 200:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="github_token_exchange_failed")
        token_data = token_resp.json()
        gh_access_token = token_data.get("access_token")
        if not gh_access_token:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="github_oauth_code_invalid_or_expired")

        # --- Fetch GitHub user profile ---
        headers = {"Authorization": f"Bearer {gh_access_token}", "Accept": "application/json"}
        user_resp = await client.get(_GITHUB_USER_URL, headers=headers)
        if user_resp.status_code != 200:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="github_user_fetch_failed")
        gh_user = user_resp.json()
        gh_id = str(gh_user["id"])
        gh_login = gh_user.get("login", "")
        gh_name = gh_user.get("name") or gh_login

        # --- Fetch primary verified email (GitHub may hide it in profile) ---
        emails_resp = await client.get(_GITHUB_EMAILS_URL, headers=headers)
        gh_email: str | None = None
        if emails_resp.status_code == 200:
            for entry in emails_resp.json():
                if entry.get("primary") and entry.get("verified"):
                    gh_email = entry["email"]
                    break
        if not gh_email:
            gh_email = gh_user.get("email")
        if not gh_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="github_account_has_no_verified_email",
            )

    # --- Find or create account ---
    normalized_email = gh_email.casefold()
    existing_registry = await session.get(AccountEmail, normalized_email)
    if existing_registry is not None:
        role_value = (
            existing_registry.role.value
            if hasattr(existing_registry.role, "value")
            else str(existing_registry.role)
        )
        resolved_role = cast(
            Literal["student", "recruiter", "admin", "academician", "institution"],
            role_value,
        )
        return TokenResponse(
            access_token=create_access_token(existing_registry.account_id, resolved_role),
            token_type="bearer",
            role=resolved_role,
        )

    if payload.role == "student":
        # Try by github_id first, then email
        result = await session.execute(select(Student).where(Student.github_id == gh_id))
        student_user = result.scalar_one_or_none()
        if student_user is None:
            result = await session.execute(select(Student).where(Student.email == normalized_email))
            student_user = result.scalar_one_or_none()
            if student_user is not None:
                student_user.github_id = gh_id
                if not student_user.github_username:
                    student_user.github_username = gh_login
                await session.commit()
        if student_user is None:
            student_user = Student(
                email=normalized_email,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                full_name=gh_name,
                github_id=gh_id,
                github_username=gh_login,
            )
            session.add(student_user)
            await session.flush()
            session.add(AccountEmail(email=student_user.email, account_id=student_user.id, role=Role.student))
            try:
                await session.commit()
                await session.refresh(student_user)
            except IntegrityError:
                await session.rollback()
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="account_already_exists")
        return TokenResponse(
            access_token=create_access_token(student_user.id, Role.student),
            token_type="bearer",
            role="student",
        )
    elif payload.role == "academician":
        acad_result = await session.execute(select(Academician).where(Academician.email == normalized_email))
        acad_user = acad_result.scalar_one_or_none()
        if acad_user is None:
            acad_user = Academician(
                email=normalized_email,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                full_name=gh_name,
                institution_name=payload.company_name or "Partner University",
                department="Computer Science & Engineering",
                designation="Assistant Professor",
                research_areas=["Artificial Intelligence", "Distributed Systems"],
            )
            session.add(acad_user)
            await session.flush()
            session.add(AccountEmail(email=acad_user.email, account_id=acad_user.id, role=Role.academician))
            try:
                await session.commit()
                await session.refresh(acad_user)
            except IntegrityError:
                await session.rollback()
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="account_already_exists")
        return TokenResponse(
            access_token=create_access_token(acad_user.id, Role.academician),
            token_type="bearer",
            role="academician",
        )
    elif payload.role == "institution":
        inst_result = await session.execute(select(Institution).where(Institution.email == normalized_email))
        inst_user = inst_result.scalar_one_or_none()
        if inst_user is None:
            inst_user = Institution(
                email=normalized_email,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                institution_name=payload.company_name or f"{gh_name} Institute",
                institution_code=f"INST-{secrets.token_hex(3).upper()}",
                state="Karnataka",
                departments=["Computer Science", "Information Technology", "Electronics"],
            )
            session.add(inst_user)
            await session.flush()
            session.add(AccountEmail(email=inst_user.email, account_id=inst_user.id, role=Role.institution))
            try:
                await session.commit()
                await session.refresh(inst_user)
            except IntegrityError:
                await session.rollback()
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="account_already_exists")
        return TokenResponse(
            access_token=create_access_token(inst_user.id, Role.institution),
            token_type="bearer",
            role="institution",
        )
    else:  # recruiter
        rec_result = await session.execute(select(Recruiter).where(Recruiter.github_id == gh_id))
        recruiter_user: Recruiter | None = rec_result.scalar_one_or_none()
        if recruiter_user is None:
            rec_email_res = await session.execute(select(Recruiter).where(Recruiter.email == normalized_email))
            recruiter_user = rec_email_res.scalar_one_or_none()
            if recruiter_user is not None:
                recruiter_user.github_id = gh_id
                await session.commit()
        if recruiter_user is None:
            company = payload.company_name or f"{gh_name}'s Company"
            recruiter_user = Recruiter(
                email=normalized_email,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                company_name=company,
                github_id=gh_id,
            )
            session.add(recruiter_user)
            await session.flush()
            session.add(AccountEmail(email=recruiter_user.email, account_id=recruiter_user.id, role=Role.recruiter))
            try:
                await session.commit()
                await session.refresh(recruiter_user)
            except IntegrityError:
                await session.rollback()
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="account_already_exists")
        return TokenResponse(
            access_token=create_access_token(recruiter_user.id, Role.recruiter),
            token_type="bearer",
            role="recruiter",
        )
