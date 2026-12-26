from datetime import UTC, datetime, timezone
from typing import Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator

from app.core.locales import is_supported_locale


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TokenResponse(APIModel):
    access_token: str
    token_type: str = "bearer"
    role: Literal["student", "recruiter", "admin", "academician", "institution"]


class PreferredLocaleUpdate(APIModel):
    preferred_locale: str = Field(min_length=2, max_length=12)

    @field_validator("preferred_locale")
    @classmethod
    def validate_preferred_locale(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not is_supported_locale(normalized):
            raise ValueError("Unsupported locale")
        return normalized


class AccountPreferenceResponse(APIModel):
    preferred_locale: str | None = None


class AccountProfileUpdate(APIModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    university: str | None = Field(default=None, max_length=255)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    company_name: str | None = Field(default=None, min_length=1, max_length=255)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Full name cannot be empty")
        return cleaned

    @field_validator("university")
    @classmethod
    def validate_university(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Company name cannot be empty")
        return cleaned


import re

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")

TYPO_DOMAINS = {
    "gamil.com": "gmail.com",
    "gmial.com": "gmail.com",
    "gmaill.com": "gmail.com",
    "gmai.com": "gmail.com",
    "gmaul.com": "gmail.com",
    "gamil.co": "gmail.com",
    "yaho.com": "yahoo.com",
    "yahooo.com": "yahoo.com",
    "yhaoo.com": "yahoo.com",
    "hotmial.com": "hotmail.com",
    "hotmai.com": "hotmail.com",
    "outlok.com": "outlook.com",
    "outloo.com": "outlook.com",
    "icoud.com": "icloud.com",
}


def _validate_email_field(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Not a valid email ID. Email must be a string.")
    normalized = value.strip().casefold()
    if not EMAIL_REGEX.match(normalized):
        raise ValueError("Not a valid email ID. Please check the email format (e.g. name@domain.com).")
    parts = normalized.split("@")
    if len(parts) != 2:
        raise ValueError("Not a valid email ID. Must contain username and domain.")
    user, domain = parts
    if domain in TYPO_DOMAINS:
        raise ValueError(f"Not a valid email ID. Did you mean @{TYPO_DOMAINS[domain]}?")
    if ".." in user or ".." in domain or domain.startswith(".") or domain.endswith("."):
        raise ValueError("Not a valid email ID.")
    domain_parts = domain.split(".")
    if len(domain_parts) < 2 or any(len(p) == 0 for p in domain_parts):
        raise ValueError("Not a valid email ID. Domain must contain a valid extension (e.g., .com, .edu).")
    tld = domain_parts[-1]
    if len(tld) < 2 or not tld.isalpha():
        raise ValueError("Not a valid email ID. Top-level domain must be valid.")
    return normalized


class StudentRegistration(APIModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)
    university: str | None = Field(default=None, max_length=255)
    graduation_year: int | None = Field(default=None, ge=2020, le=2100)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_field(v)


class RecruiterRegistration(APIModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    company_name: str = Field(min_length=1, max_length=255)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_field(v)


class LoginRequest(APIModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_field(v)


class GoogleAuthRequest(APIModel):
    credential: str = Field(min_length=10)
    role: Literal["student", "recruiter", "academician", "institution"] = "student"
    company_name: str | None = Field(default=None, max_length=255)


class GitHubOAuthURLResponse(APIModel):
    url: str


class GitHubAuthExchangeRequest(APIModel):
    code: str = Field(min_length=1)
    role: Literal["student", "recruiter"] = "student"
    company_name: str | None = Field(default=None, max_length=255)


class ForgotPasswordRequest(APIModel):
    email: str = Field(min_length=3, max_length=320)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_field(v)


class ForgotPasswordResponse(APIModel):
    message: str
    email: str
    dev_reset_url: str | None = None
    dev_token: str | None = None


class VerifyResetTokenRequest(APIModel):
    token: str = Field(min_length=1)


class VerifyResetTokenResponse(APIModel):
    valid: bool
    email: str | None = None
    role: str | None = None
    message: str | None = None


class ResetPasswordRequest(APIModel):
    token: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class ResetPasswordResponse(APIModel):
    message: str
    email: str | None = None


class AcademicianRegistration(APIModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)
    institution_name: str = Field(min_length=1, max_length=255)
    department: str = Field(min_length=1, max_length=120)
    designation: str = Field(min_length=1, max_length=120)
    research_areas: list[str] = Field(default_factory=list)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_field(v)


class InstitutionRegistration(APIModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    institution_name: str = Field(min_length=1, max_length=255)
    institution_code: str = Field(min_length=1, max_length=64)
    state: str | None = Field(default=None, max_length=100)
    departments: list[str] = Field(default_factory=list)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_field(v)


class EvidenceCreate(APIModel):
    evidence_type: Literal[
        "coursework", "project", "competition", "certification", "micro_credential"
    ]
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=20_000)
    external_url: AnyHttpUrl | None = None


class EvidenceUpdate(APIModel):
    evidence_type: (
        Literal[
            "coursework", "project", "competition", "certification", "micro_credential"
        ]
        | None
    ) = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=20_000)
    external_url: AnyHttpUrl | None = None


class EvidenceResponse(APIModel):
    id: UUID
    evidence_type: str
    title: str
    description: str
    external_url: str | None
    extraction_status: str
    submitted_at: datetime


class ExtractionJobResponse(APIModel):
    status: str
    attempt_count: int
    max_attempts: int
    next_retry_at: datetime | None
    user_message: str | None
    provider: str | None


class ExtractedSkillResponse(APIModel):
    id: UUID
    skill_id: UUID
    canonical_name: str
    extraction_confidence: float
    verification_tier: str
    source_evidence_id: UUID
    evidence_span: str | None = None


class EvidenceDetail(EvidenceResponse):
    extracted_skills: list[ExtractedSkillResponse]
    extraction_job: ExtractionJobResponse | None = None


class CandidateContact(APIModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    github_links: list[str] = Field(default_factory=list)
    portfolio_links: list[str] = Field(default_factory=list)


class EducationEntry(APIModel):
    institution: str
    detail: str
    source_span: str


class ExperienceEntry(APIModel):
    title: str
    description: str
    source_span: str


class ProjectEntry(APIModel):
    title: str
    description: str
    source_span: str


class CertificationEntry(APIModel):
    name: str
    detail: str
    source_span: str


class AchievementEntry(APIModel):
    title: str
    detail: str
    source_span: str


class ResumeParsedData(APIModel):
    contact: CandidateContact = Field(default_factory=CandidateContact)
    education: list[EducationEntry] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    certifications: list[CertificationEntry] = Field(default_factory=list)
    achievements: list[AchievementEntry] = Field(default_factory=list)
    explicit_technical_skills: list[str] = Field(default_factory=list)
    prohibited_attribute_labels: list[str] = Field(default_factory=list)


class ResumeDocumentResponse(APIModel):
    id: UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    checksum: str
    parse_status: str
    parser_version: str
    uploaded_at: datetime
    parsed_at: datetime | None
    is_active: bool
    safe_error_message: str | None
    parsed_summary: ResumeParsedData | None = None
    generated_evidence_count: int = 0
    skills_status: str = "not_started"
    completed_jobs: int = 0
    failed_jobs: int = 0
    pending_jobs: int = 0
    total_jobs: int = 0


class LinkedInCounts(APIModel):
    positions: int = 0
    projects: int = 0
    certifications: int = 0
    skills: int = 0
    education: int = 0
    publications: int = 0
    courses: int = 0
    languages: int = 0


class LinkedInParsedSummary(APIModel):
    counts: LinkedInCounts = Field(default_factory=LinkedInCounts)
    discovered_skills: list[str] = Field(default_factory=list)
    categories_present: list[str] = Field(default_factory=list)
    total_records: int = 0


class LinkedInImportResponse(APIModel):
    id: UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    checksum: str
    parse_status: str
    parser_version: str
    uploaded_at: datetime
    parsed_at: datetime | None
    is_active: bool
    safe_error_message: str | None
    parsed_summary: LinkedInParsedSummary | None = None
    generated_evidence_count: int = 0
    skills_status: str = "not_started"


class VerificationRequest(APIModel):
    # Legacy values remain accepted while every request runs the complete GitHub check suite.
    check_type: Literal[
        "github_repository_accessibility", "github_commit_match", "github_project"
    ] = "github_project"


class VerificationCheckResponse(APIModel):
    check_type: str
    result: Literal["pass", "partial", "fail", "not_applicable"]
    details: dict[str, object]
    checked_at: datetime | None


class VerificationResponse(APIModel):
    result: str
    details: dict[str, object]
    verification_tier: Literal["verified", "partially_verified", "unverified"]
    checks: list[VerificationCheckResponse]


class GitHubIdentityUpdate(APIModel):
    github_username: str = Field(min_length=1, max_length=39)

    @field_validator("github_username", mode="before")
    @classmethod
    def github_username_is_plain_handle(cls, value: str) -> str:
        import re

        if not isinstance(value, str):
            raise TypeError("GitHub username is invalid")
        normalized = value.strip().rstrip("/")
        if "github.com/" in normalized:
            normalized = normalized.split("github.com/")[-1].split("/")[0].strip()
        elif normalized.startswith("@"):
            normalized = normalized.lstrip("@").strip()

        if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", normalized):
            raise ValueError("GitHub username is invalid. Please provide a valid username like 'itisnik' or 'octocat'.")
        return normalized


class GitHubIdentityResponse(APIModel):
    github_username: str | None
    association_status: Literal["not_linked", "claimed"]
    identity_authenticated: bool = False


class RecruiterEvidenceConsentUpdate(APIModel):
    recruiter_evidence_consent: bool


class RecruiterEvidenceConsentResponse(APIModel):
    recruiter_evidence_consent: bool


class SkillResponse(APIModel):
    id: UUID
    canonical_name: str
    category: str
    aliases: list[str]


class InternshipRequirementCreate(APIModel):
    skill_id: UUID
    is_required: bool = True
    weight: float = Field(default=1.0, gt=0, le=10)


class InternshipRequirementResponse(InternshipRequirementCreate):
    id: UUID


class InternshipCreate(APIModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=20_000)
    requirements: list[InternshipRequirementCreate] = Field(min_length=1, max_length=50)

    @field_validator("requirements")
    @classmethod
    def unique_requirement_skills(
        cls, values: list[InternshipRequirementCreate]
    ) -> list[InternshipRequirementCreate]:
        if len({value.skill_id for value in values}) != len(values):
            raise ValueError("Each skill may appear only once in requirements")
        return values


class InternshipUpdate(APIModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=20_000)
    requirements: list[InternshipRequirementCreate] | None = Field(
        default=None, min_length=1, max_length=50
    )

    @field_validator("requirements")
    @classmethod
    def unique_updated_requirement_skills(
        cls, values: list[InternshipRequirementCreate] | None
    ) -> list[InternshipRequirementCreate] | None:
        if values is not None and len({value.skill_id for value in values}) != len(
            values
        ):
            raise ValueError("Each skill may appear only once in requirements")
        return values


class InternshipResponse(APIModel):
    id: UUID
    title: str
    description: str
    recruiter_id: UUID
    created_at: datetime
    requirements: list[InternshipRequirementResponse] = Field(default_factory=list)


class ExternalJobRequirementResponse(APIModel):
    id: UUID
    skill_id: UUID
    skill_name: str
    is_required: bool
    weight: float
    confidence: float
    source_span: str


class ExternalJobResponse(APIModel):
    id: UUID
    provider: str
    provider_source: str
    external_id: str
    title: str
    company_name: str
    description: str
    location: str | None
    remote_status: str | None
    employment_type: str | None
    experience_level: str | None
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    apply_url: str | None
    source_url: str
    posted_at: datetime | None
    expires_at: datetime | None
    first_seen_at: datetime
    last_seen_at: datetime
    last_synced_at: datetime
    is_active: bool
    requirements: list[ExternalJobRequirementResponse] = Field(default_factory=list)


class ExternalJobSyncRequest(APIModel):
    provider: str = Field(min_length=1, max_length=64, pattern="^[a-z0-9_-]+$")
    source_key: str = Field(min_length=1, max_length=120, pattern="^[A-Za-z0-9_-]+$")


class ExternalJobSyncResponse(APIModel):
    provider: str
    provider_source: str
    created: int
    updated: int
    marked_inactive: int
    synced: int
    synced_at: datetime


class ProviderStatusItem(APIModel):
    provider: str
    name: str
    status: str  # "disabled" | "configured" | "fixture" | "degraded" | "live" | "unavailable"
    badge_label: str
    search_supported: bool
    status_tracking_supported: bool
    active_jobs_count: int = 0
    last_synced_at: datetime | None = None
    reason: str | None = None


class ExternalJobSyncAllResponse(APIModel):
    total_created: int
    total_updated: int
    total_synced: int
    providers: dict[str, Any]
    synced_at: datetime


ItemT = TypeVar("ItemT")


class PaginatedResponse(APIModel, Generic[ItemT]):
    page: int
    page_size: int
    total: int
    items: list[ItemT]


class MatchResponse(APIModel):
    id: UUID
    student_id: UUID
    internship_id: UUID
    deterministic_score: float
    semantic_score: float
    verification_bonus: float
    final_score: float
    score_version: str
    internship_title: str | None = None
    candidate_label: str | None = None
    is_stale: bool = False


class ExplanationItem(APIModel):
    skill_id: UUID
    skill_name: str
    is_required: bool = True
    status: str
    contribution: float
    evidence_id: UUID | None
    evidence_title: str | None
    matched_skill_id: UUID | None = None
    matched_skill_name: str | None = None
    semantic_similarity: float | None = None
    deterministic_contribution: float = 0.0
    semantic_contribution: float = 0.0
    verification_contribution: float = 0.0
    total_contribution: float = 0.0
    extraction_confidence: float | None = None
    verification_tier: str | None = None


class ExplanationResponse(APIModel):
    lines: list[str]
    items: list[ExplanationItem]
    deterministic_score: float
    semantic_score: float
    verification_bonus: float
    final_score: float
    score_version: str


class ExternalJobMatchResponse(APIModel):
    id: UUID
    student_id: UUID
    external_job_id: UUID
    title: str
    company_name: str
    provider: str
    external_id: str
    source_url: str
    location: str | None
    remote_status: str | None
    posted_at: datetime | None
    is_active: bool
    deterministic_score: float
    semantic_score: float
    verification_bonus: float
    final_score: float
    score_version: str
    is_stale: bool
    explanation: ExplanationResponse


class ExternalJobMatchStateResponse(APIModel):
    matching_status: Literal[
        "ready", "not_computed", "insufficient_requirements", "inactive"
    ]
    match: ExternalJobMatchResponse | None = None


class ApplicationCreate(APIModel):
    external_job_id: UUID
    external_job_match_id: UUID


class ApplicationResponse(APIModel):
    id: UUID
    student_id: UUID
    external_job_id: UUID
    external_job_match_id: UUID
    resume_document_id: UUID
    status: Literal[
        "approval_pending",
        "approved",
        "preparing",
        "needs_input",
        "prepared",
        "ready_to_submit",
        "submitting",
        "submitted",
        "failed",
        "unknown_submission_state",
        "manual_apply",
        "withdrawn",
    ]
    application_snapshot: dict[str, object]
    application_fingerprint: str
    approved_fingerprint: str | None
    provider_capabilities: dict[str, bool]
    provider_schema_version: str | None
    execution_payload_fingerprint: str | None
    ready_payload_fingerprint: str | None
    manual_apply_url: str | None
    approved_at: datetime | None
    approval_revoked_at: datetime | None
    prepared_at: datetime | None
    ready_at: datetime | None
    submitted_at: datetime | None
    withdrawn_at: datetime | None
    tracking_status: (
        Literal[
            "submitted",
            "received",
            "in_review",
            "rejected",
            "interview",
            "offer",
            "hired",
            "withdrawn",
            "unknown",
        ]
        | None
    )
    tracking_status_source: Literal["system", "provider", "user", "admin"] | None
    tracking_updated_at: datetime | None
    created_at: datetime
    updated_at: datetime
    is_approval_stale: bool = False


class ApplicationFieldResponse(APIModel):
    field_id: str
    label: str
    field_type: str
    required: bool
    category: str
    allowed_values: list[str]
    sensitive: bool
    source: str
    answer: object | None = None
    answer_source: str | None
    requires_user_input: bool
    is_answered: bool


class ApplicationFormResponse(APIModel):
    application_id: UUID
    provider: str
    provider_auto_apply: bool
    provider_schema_version: str | None
    payload_fingerprint: str | None
    unresolved_field_ids: list[str]
    is_assisted: bool
    submission_capability: dict[str, bool | str]
    fields: list[ApplicationFieldResponse]


class ApplicationAnswersUpdate(APIModel):
    answers: dict[str, Any] = Field(min_length=1, max_length=100)


class JobDiscoveryCreate(APIModel):
    name: str = Field(min_length=1, max_length=80)
    enabled: bool = True
    query: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=255)
    remote_preference: bool | None = None
    employment_type: str | None = Field(default=None, max_length=64)
    experience_level: str | None = Field(default=None, max_length=64)
    providers: list[Literal["greenhouse", "lever", "ashby"]] = Field(
        min_length=1, max_length=3
    )
    freshness_days: int = Field(default=30, ge=1, le=90)
    minimum_match_score: float = Field(default=0.2, ge=0.0, le=1.0)
    cadence_hours: Literal[6, 12, 24] = 24


class JobDiscoveryUpdate(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    enabled: bool | None = None
    query: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=255)
    remote_preference: bool | None = None
    employment_type: str | None = Field(default=None, max_length=64)
    experience_level: str | None = Field(default=None, max_length=64)
    providers: list[Literal["greenhouse", "lever", "ashby"]] | None = Field(
        default=None, min_length=1, max_length=3
    )
    freshness_days: int | None = Field(default=None, ge=1, le=90)
    minimum_match_score: float | None = Field(default=None, ge=0.0, le=1.0)
    cadence_hours: Literal[6, 12, 24] | None = None


class JobDiscoveryResponse(APIModel):
    id: UUID
    student_id: UUID
    name: str
    enabled: bool
    query: str | None
    location: str | None
    remote_preference: bool | None
    employment_type: str | None
    experience_level: str | None
    providers: list[str]
    freshness_days: int
    minimum_match_score: float
    cadence_hours: int
    last_run_at: datetime | None
    next_run_at: datetime | None
    created_at: datetime
    updated_at: datetime


class JobDiscoveryRunResponse(APIModel):
    id: UUID
    discovery_id: UUID
    status: Literal["queued", "running", "completed", "partial", "failed"]
    providers_requested: list[str]
    provider_results: dict[str, object]
    jobs_seen: int
    jobs_created: int
    jobs_updated: int
    recommendations_created: int
    recommendations_changed: int
    safe_error: str | None
    started_at: datetime
    completed_at: datetime | None


class AutomationPolicyInput(APIModel):
    name: str = Field(min_length=1, max_length=80)
    enabled: bool = False
    priority: int = Field(default=100, ge=0, le=1000)
    minimum_match_score: float = Field(default=0.2, ge=0.0, le=1.0)
    allowed_providers: list[Literal["greenhouse", "lever", "ashby"]] = Field(
        default_factory=list, max_length=3
    )
    allowed_locations: list[str] = Field(default_factory=list, max_length=20)
    remote_preference: bool | None = None
    employment_types: list[str] = Field(default_factory=list, max_length=10)
    experience_levels: list[str] = Field(default_factory=list, max_length=10)
    required_skills_any: list[UUID] = Field(default_factory=list, max_length=30)
    required_skills_all: list[UUID] = Field(default_factory=list, max_length=30)
    excluded_skills: list[UUID] = Field(default_factory=list, max_length=30)
    excluded_companies: list[str] = Field(default_factory=list, max_length=20)
    excluded_keywords: list[str] = Field(default_factory=list, max_length=20)
    maximum_jobs_per_run: int = Field(default=25, ge=1, le=100)
    maximum_review_intents_per_run: int = Field(default=5, ge=0, le=10)
    maximum_review_intents_per_day: int = Field(default=5, ge=0, le=10)
    maximum_pending_review_queue_size: int = Field(default=25, ge=0, le=100)
    auto_create_review_intent: bool = False


class AutomationPolicyUpdate(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    enabled: bool | None = None
    priority: int | None = Field(default=None, ge=0, le=1000)
    minimum_match_score: float | None = Field(default=None, ge=0.0, le=1.0)
    allowed_providers: list[Literal["greenhouse", "lever", "ashby"]] | None = Field(
        default=None, max_length=3
    )
    allowed_locations: list[str] | None = Field(default=None, max_length=20)
    remote_preference: bool | None = None
    employment_types: list[str] | None = Field(default=None, max_length=10)
    experience_levels: list[str] | None = Field(default=None, max_length=10)
    required_skills_any: list[UUID] | None = Field(default=None, max_length=30)
    required_skills_all: list[UUID] | None = Field(default=None, max_length=30)
    excluded_skills: list[UUID] | None = Field(default=None, max_length=30)
    excluded_companies: list[str] | None = Field(default=None, max_length=20)
    excluded_keywords: list[str] | None = Field(default=None, max_length=20)
    maximum_jobs_per_run: int | None = Field(default=None, ge=1, le=100)
    maximum_review_intents_per_run: int | None = Field(default=None, ge=0, le=10)
    maximum_review_intents_per_day: int | None = Field(default=None, ge=0, le=10)
    maximum_pending_review_queue_size: int | None = Field(default=None, ge=0, le=100)
    auto_create_review_intent: bool | None = None


class AutomationPolicyResponse(AutomationPolicyInput):
    id: UUID
    student_id: UUID
    last_applied_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AutomationQueueItem(APIModel):
    external_job_id: UUID
    match_id: UUID
    title: str
    company_name: str
    provider: str
    final_score: float
    policy_id: UUID
    policy_name: str
    policy_reason: list[str]
    application_id: UUID | None = None
    application_status: str | None = None
    active_resume_filename: str | None = None
    explanation: ExplanationResponse


class ManualSubmissionRecord(APIModel):
    submitted_at: datetime | None = None
    provider_reference: str | None = Field(
        default=None, max_length=255, pattern=r"^[A-Za-z0-9._:-]+$"
    )


class ApplicationStatusEventResponse(APIModel):
    id: UUID
    application_id: UUID
    event_type: str
    status: (
        Literal[
            "submitted",
            "received",
            "in_review",
            "rejected",
            "interview",
            "offer",
            "hired",
            "withdrawn",
            "unknown",
        ]
        | None
    )
    source: Literal["system", "provider", "user", "admin"]
    provider_status: str | None
    safe_metadata: dict[str, object]
    created_at: datetime


class ApplicationSubmissionAttemptResponse(APIModel):
    id: UUID
    application_id: UUID
    payload_fingerprint: str
    status: Literal[
        "submitting",
        "submitted",
        "retryable_failure",
        "failed",
        "unknown_submission_state",
    ]
    attempt_count: int
    started_at: datetime
    completed_at: datetime | None
    provider_response_id: str | None
    result_type: str | None
    safe_error: str | None


class TeamSuggestionRequest(APIModel):
    target_skill_set: list[str] = Field(min_length=1, max_length=50)
    pool: list[str] = Field(min_length=2, max_length=100)


class TeamSuggestion(APIModel):
    pair: tuple[str, str]
    complementarity_score: float


class PassportResponse(APIModel):
    skills: list[ExtractedSkillResponse]
    evidence: list[EvidenceResponse]


class ProfileEvidenceSupport(APIModel):
    evidence_id: UUID
    title: str
    evidence_type: str
    origin: Literal["manual", "resume", "linkedin_export"]
    verification_tier: Literal["verified", "partially_verified", "unverified"]
    extraction_confidence: float
    effective_confidence: float
    evidence_span: str
    source_types: list[str]
    likely_duplicate_of: UUID | None = None


class ProfileSkill(APIModel):
    skill_id: UUID
    canonical_name: str
    category: str
    supports: list[ProfileEvidenceSupport]
    supporting_evidence_count: int
    independent_evidence_count: int
    source_types: list[str]
    source_diversity: int
    highest_verification_tier: Literal["verified", "partially_verified", "unverified"]
    verification_summary: str
    summary_confidence: float


class ActiveResumeReference(APIModel):
    id: UUID
    original_filename: str
    parse_status: str
    parsed_at: datetime | None


class ActiveLinkedInReference(APIModel):
    id: UUID
    original_filename: str
    parse_status: str
    parsed_at: datetime | None


class ProfileCompleteness(APIModel):
    has_active_resume: bool
    has_linkedin_import: bool = False
    has_project_evidence: bool
    has_verified_evidence: bool
    has_evidence_backed_skills: bool
    has_github_identity: bool


class CandidateProfileResponse(APIModel):
    student_id: UUID
    skills: list[ProfileSkill]
    active_resume: ActiveResumeReference | None
    active_linkedin_import: ActiveLinkedInReference | None = None
    github_identity_status: Literal["not_linked", "claimed"]
    profile_completeness: ProfileCompleteness


class MatchingProfileSkill(APIModel):
    skill_id: UUID
    evidence_id: UUID
    effective_confidence: float
    verification_tier: Literal["verified", "partially_verified", "unverified"]


class MatchingProfileResponse(APIModel):
    """Narrow fairness-safe representation; this is not an API candidate dossier."""

    student_id: UUID
    skills: list[MatchingProfileSkill]


# =========================================================================
# SIH 26044 Ecosystem Contracts: Career Goals, Assessments, Learning, Placement, Faculty, Collaboration, Analytics
# =========================================================================

class CareerGoalsUpdate(APIModel):
    target_roles: list[str] = Field(default_factory=list)
    target_industry: str | None = None
    target_skills: list[str] = Field(default_factory=list)
    target_salary_lpa: float | None = None
    ambition_level: str = "entry_level"


class CareerGoalsResponse(APIModel):
    target_roles: list[str] = Field(default_factory=list)
    target_industry: str | None = None
    target_skills: list[str] = Field(default_factory=list)
    target_salary_lpa: float | None = None
    ambition_level: str = "entry_level"


class SkillGapItem(APIModel):
    skill_name: str
    category: str
    status: Literal["verified", "assessed", "missing", "in_progress"]
    proficiency_score: float  # 0.0 to 1.0
    importance: Literal["critical", "high", "medium", "optional"]
    recommended_action: str


class SkillGapAnalysisResponse(APIModel):
    target_role: str
    overall_readiness_score: float  # 0.0 to 100.0
    matched_skills_count: int
    missing_skills_count: int
    gap_items: list[SkillGapItem]
    top_recommended_courses: list[str]


class AssessmentQuestionResponse(APIModel):
    id: UUID
    question_text: str
    question_type: str
    options: list[str]
    points: int


class AssessmentResponse(APIModel):
    id: UUID
    title: str
    canonical_skill_name: str
    category: str
    difficulty: str
    duration_minutes: int
    passing_score: int
    questions: list[AssessmentQuestionResponse] = Field(default_factory=list)


class AssessmentSummaryResponse(APIModel):
    id: UUID
    title: str
    canonical_skill_name: str
    category: str
    difficulty: str
    duration_minutes: int
    passing_score: int
    question_count: int


class AssessmentSubmitRequest(APIModel):
    answers: dict[str, str]  # question_id -> selected option or answer string


class AssessmentAttemptResponse(APIModel):
    id: UUID
    assessment_id: UUID
    assessment_title: str
    score: float
    total_points: int
    percentage: float
    passed: bool
    breakdown: dict[str, Any] = Field(default_factory=dict)
    completed_at: datetime



class LearningCourseResponse(APIModel):
    id: UUID
    title: str
    provider: str
    category: str
    difficulty: str
    duration_hours: int
    url: str
    rating: float
    description: str
    skills: list[str]
    is_enrolled: bool = False
    progress: int = 0
    recommendation_reason: str | None = None


class CourseEnrollmentResponse(APIModel):
    id: UUID
    course_id: UUID
    course_title: str
    provider: str
    status: str
    progress: int
    enrolled_at: datetime
    completed_at: datetime | None = None


class CourseProgressUpdate(APIModel):
    progress: int = Field(ge=0, le=100)


class PlacementDriveResponse(APIModel):
    id: UUID
    company_name: str
    title: str
    description: str
    role_type: str
    ctc_lpa: float
    eligible_departments: list[str]
    minimum_cgpa: float
    passing_year: int
    drive_date: datetime
    status: str
    required_skills: list[str]
    is_registered: bool = False
    registration_status: str | None = None


class PlacementRegistrationRequest(APIModel):
    placement_drive_id: UUID
    notes: str | None = None


class FacultyPassportResponse(APIModel):
    id: UUID
    email: str
    full_name: str
    institution_name: str
    department: str
    designation: str
    research_areas: list[str] = Field(default_factory=list)
    bio: str | None = None
    years_experience: int = 0
    technical_skills: list[str] = Field(default_factory=list)
    certifications: list[dict[str, Any]] = Field(default_factory=list)
    publications: list[dict[str, Any]] = Field(default_factory=list)
    patents: list[dict[str, Any]] = Field(default_factory=list)
    past_industry_experience: list[dict[str, Any]] = Field(default_factory=list)
    completed_fdps: list[dict[str, Any]] = Field(default_factory=list)
    completed_trainings: list[dict[str, Any]] = Field(default_factory=list)
    collaboration_availability: str = "available"
    phone: str | None = None
    linkedin_url: str | None = None
    google_scholar_url: str | None = None
    active_collaborations_count: int = 0
    completed_collaborations_count: int = 0
    total_grants_secured: float = 0.0


class FacultyPassportUpdateRequest(APIModel):
    full_name: str | None = None
    institution_name: str | None = None
    department: str | None = None
    designation: str | None = None
    research_areas: list[str] | None = None
    bio: str | None = None
    years_experience: int | None = None
    technical_skills: list[str] | None = None
    certifications: list[dict[str, Any]] | None = None
    publications: list[dict[str, Any]] | None = None
    patents: list[dict[str, Any]] | None = None
    past_industry_experience: list[dict[str, Any]] | None = None
    completed_fdps: list[dict[str, Any]] | None = None
    completed_trainings: list[dict[str, Any]] | None = None
    collaboration_availability: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    google_scholar_url: str | None = None


class FacultyOpportunityResponse(APIModel):
    id: UUID
    title: str
    opportunity_type: str
    organization_name: str
    description: str
    domain: str
    stipend_or_grant: float | None = None
    duration_weeks: int
    deadline: datetime | None = None
    status: str
    objectives: list[str] = Field(default_factory=list)
    mode: str = "hybrid"
    location: str | None = None
    eligibility: str | None = None
    required_expertise: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    required_documents: list[str] = Field(default_factory=list)
    contact_email: str | None = None
    contact_person: str | None = None
    discovery_type: str = "funding"
    collaboration_types: list[str] = Field(default_factory=list)
    website_url: str | None = None
    profile_metadata: dict[str, Any] = Field(default_factory=dict)
    has_applied: bool = False
    application_status: str | None = None
    application_id: UUID | None = None
    is_saved: bool = False
    recommendation_score: float = Field(default=0.0, ge=0.0, le=1.0)
    recommendation_version: str = "faculty-hub-v1"
    recommendation_components: dict[str, float] = Field(default_factory=dict)
    why_recommended: list[str] = Field(default_factory=list)


class FacultyApplicationRequest(APIModel):
    opportunity_id: UUID
    proposal_text: str = Field(default="", min_length=0)
    proposal_title: str | None = None
    application_type: str = "general"
    problem_statement: str | None = None
    objectives: list[str] = Field(default_factory=list)
    methodology: str | None = None
    team_members: list[dict[str, Any]] = Field(default_factory=list)
    student_researchers: list[dict[str, Any]] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    milestones: list[dict[str, Any]] = Field(default_factory=list)
    timeline_weeks: int | None = None
    budget_requested: float | None = None
    industry_support_required: str | None = None
    attachments: list[dict[str, Any]] = Field(default_factory=list)
    is_draft: bool = False


class FacultyApplicationUpdateRequest(APIModel):
    proposal_title: str | None = None
    proposal_text: str | None = None
    problem_statement: str | None = None
    objectives: list[str] | None = None
    methodology: str | None = None
    team_members: list[dict[str, Any]] | None = None
    student_researchers: list[dict[str, Any]] | None = None
    deliverables: list[str] | None = None
    milestones: list[dict[str, Any]] | None = None
    timeline_weeks: int | None = None
    budget_requested: float | None = None
    industry_support_required: str | None = None
    attachments: list[dict[str, Any]] | None = None
    status: str | None = None
    completion_report: str | None = None


class FacultyApplicationResponse(APIModel):
    id: UUID
    opportunity_id: UUID
    opportunity_title: str
    organization_name: str
    opportunity_type: str
    status: str
    application_type: str = "general"
    proposal_title: str | None = None
    proposal_text: str | None = None
    problem_statement: str | None = None
    objectives: list[str] = Field(default_factory=list)
    methodology: str | None = None
    team_members: list[dict[str, Any]] = Field(default_factory=list)
    student_researchers: list[dict[str, Any]] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    milestones: list[dict[str, Any]] = Field(default_factory=list)
    timeline_weeks: int | None = None
    budget_requested: float | None = None
    industry_support_required: str | None = None
    attachments: list[dict[str, Any]] = Field(default_factory=list)
    reviewer_notes: str | None = None
    feedback: str | None = None
    industry_mentor_name: str | None = None
    industry_mentor_email: str | None = None
    engagement_status: str = "not_started"
    start_date: datetime | None = None
    end_date: datetime | None = None
    completion_report: str | None = None
    completion_certificate_url: str | None = None
    rating_or_grade: str | None = None
    outcome_type: str | None = None
    outcome_details: dict[str, Any] = Field(default_factory=dict)
    applied_at: datetime
    updated_at: datetime | None = None
    workspace_id: UUID | None = None
    faculty_name: str | None = None
    faculty_department: str | None = None
    faculty_institution: str | None = None


class FacultyApplicationStatusUpdateRequest(APIModel):
    status: str
    reviewer_notes: str | None = None
    feedback: str | None = None
    industry_mentor_name: str | None = None
    industry_mentor_email: str | None = None


class CollaborationWorkspaceResponse(APIModel):
    id: UUID
    application_id: UUID | None = None
    challenge_id: UUID | None = None
    title: str
    collaboration_type: str
    organization_name: str
    faculty_lead_id: UUID
    faculty_lead_name: str | None = None
    faculty_lead_department: str | None = None
    industry_lead_name: str
    industry_lead_email: str | None = None
    status: str
    progress_percentage: int = 0
    objectives: list[str] = Field(default_factory=list)
    participants: list[dict[str, Any]] = Field(default_factory=list)
    milestones: list[dict[str, Any]] = Field(default_factory=list)
    tasks: list[dict[str, Any]] = Field(default_factory=list)
    meetings: list[dict[str, Any]] = Field(default_factory=list)
    discussion_posts: list[dict[str, Any]] = Field(default_factory=list)
    deliverables: list[dict[str, Any]] = Field(default_factory=list)
    feedback: list[dict[str, Any]] = Field(default_factory=list)
    outcome_summary: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    created_at: datetime
    updated_at: datetime


class WorkspaceMilestoneUpdate(APIModel):
    milestone_id: str
    title: str | None = None
    status: str  # pending, in_progress, completed
    due_date: str | None = None
    notes: str | None = None


class WorkspaceTaskCreate(APIModel):
    title: str
    assigned_to: str
    due_date: str | None = None
    priority: str = "medium"
    status: str = "todo"


class WorkspaceTaskUpdate(APIModel):
    task_id: str
    status: str  # todo, in_progress, done


class WorkspaceDiscussionPostCreate(APIModel):
    author_name: str
    author_role: str  # faculty, industry_mentor, student
    content: str


class WorkspaceDeliverableSubmit(APIModel):
    title: str
    deliverable_type: str  # report, code, dataset, paper, presentation
    url_or_key: str
    notes: str | None = None


class WorkspaceFeedbackSubmit(APIModel):
    author_name: str
    author_role: str
    rating: int = 5
    comments: str


class FacultyEventRegistrationCreate(APIModel):
    event_id: UUID
    event_type: str = "workshop"  # workshop, guest_lecture, mentorship, fdp, challenge
    event_title: str
    host_organization: str
    role: str = "attendee"  # attendee, speaker, coordinator
    scheduled_at: datetime | None = None


class FacultyEventRegistrationResponse(APIModel):
    id: UUID
    faculty_id: UUID
    event_id: UUID
    event_type: str
    event_title: str
    host_organization: str
    role: str
    status: str
    feedback: str | None = None
    certificate_url: str | None = None
    scheduled_at: datetime | None = None
    registered_at: datetime


class FacultyNotificationResponse(APIModel):
    id: UUID
    faculty_id: UUID
    title: str
    message: str
    category: str
    is_read: bool
    link_url: str | None = None
    created_at: datetime


class FacultyCollaborationHistoryItem(APIModel):
    id: UUID
    title: str
    collaboration_type: str
    organization_name: str
    role: str
    duration_weeks: int | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    status: str
    outcome_summary: str | None = None
    outcome_type: str | None = None
    certificate_url: str | None = None
    stipend_or_grant: float | None = None


class FacultyAdvisedProjectResponse(APIModel):
    challenge_id: UUID
    title: str
    host_company: str
    problem_statement: str
    duration_weeks: int
    milestones: list[dict[str, Any]] = Field(default_factory=list)
    student_teams: list[dict[str, Any]] = Field(default_factory=list)
    advisor_feedback: list[dict[str, Any]] = Field(default_factory=list)
    status: str


class FacultyProjectFeedbackRequest(APIModel):
    project_application_id: UUID
    feedback: str
    grade_or_endorsement: str | None = None


class MentorshipSessionResponse(APIModel):
    id: UUID
    mentor_name: str
    mentor_company: str
    mentor_role: str
    domain: str
    scheduled_at: datetime
    duration_minutes: int
    meeting_link: str | None
    max_participants: int
    description: str


class InnovationChallengeResponse(APIModel):
    id: UUID
    challenge_type: str = "hackathon"
    title: str
    host_company: str
    problem_statement: str
    prize_pool: str
    team_size: int = 1
    duration_weeks: int = 4
    mentor_name: str | None = None
    deliverables: list[str] = Field(default_factory=list)
    milestones: list[dict[str, Any]] = Field(default_factory=list)
    deadline: datetime
    tags: list[str]
    status: str



class InstitutionSkillDistribution(APIModel):
    skill_name: str
    student_count: int
    average_proficiency: float
    verified_ratio: float


class DepartmentMetric(APIModel):
    department: str
    total_students: int
    verified_skills_average: float
    placement_rate: float
    internship_rate: float


class InstitutionAnalyticsOverview(APIModel):
    institution_name: str
    total_students: int
    total_verified_skills: int
    active_internships: int
    placements_secured: int
    overall_employability_index: float
    department_metrics: list[DepartmentMetric]
    top_skills_distribution: list[InstitutionSkillDistribution]
    market_skill_demand_gaps: list[dict[str, Any]]


# =========================================================================
# Internship Engagement & Mentor Feedback Contracts
# =========================================================================

class InternshipEngagementCreate(APIModel):
    internship_id: UUID
    student_id: UUID
    mentor_name: str | None = None
    mentor_email: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    milestones: list[dict[str, Any]] | None = None


class InternshipEngagementUpdate(APIModel):
    status: str | None = None  # applied, shortlisted, selected, active, completed, rejected, withdrawn
    progress_percentage: int | None = Field(default=None, ge=0, le=100)
    mentor_name: str | None = None
    mentor_email: str | None = None
    completion_notes: str | None = None
    final_rating: float | None = Field(default=None, ge=1.0, le=5.0)


class MilestoneUpdateRequest(APIModel):
    milestone_id: str
    status: str  # pending, submitted, completed, rejected
    submission_text: str | None = None
    feedback: str | None = None


class MentorFeedbackRequest(APIModel):
    technical_skills_rating: float = Field(ge=1.0, le=5.0)
    communication_rating: float = Field(ge=1.0, le=5.0)
    teamwork_rating: float = Field(ge=1.0, le=5.0)
    problem_solving_rating: float = Field(ge=1.0, le=5.0)
    overall_rating: float = Field(ge=1.0, le=5.0)
    comments: str = Field(min_length=5)


class InternshipEngagementResponse(APIModel):
    id: UUID
    internship_id: UUID
    student_id: UUID
    recruiter_id: UUID
    internship_title: str
    company_name: str
    student_name: str | None = None
    mentor_id: UUID | None = None
    mentor_name: str | None = None
    mentor_email: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    status: str
    progress_percentage: int
    milestones: list[dict[str, Any]]
    mentor_feedback: dict[str, Any] | None = None
    final_rating: float | None = None
    completion_notes: str | None = None
    created_at: datetime


# =========================================================================
# Placement Drive Recruiter Management Contracts
# =========================================================================

class PlacementDriveCreate(APIModel):
    company_name: str = Field(min_length=2, max_length=255)
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(min_length=10)
    role_type: str = Field(default="Software Engineer", max_length=80)
    ctc_lpa: float = Field(default=12.0, ge=1.0, le=200.0)
    eligible_departments: list[str] = Field(default_factory=list)
    minimum_cgpa: float = Field(default=7.0, ge=0.0, le=10.0)
    passing_year: int = Field(default=2025, ge=2020, le=2030)
    drive_date: datetime
    required_skills: list[str] = Field(min_length=1)


class PlacementRegistrationStageUpdate(APIModel):
    stage: str  # registered, shortlisted, interview_scheduled, interviewed, offered, accepted, rejected, withdrawn
    interview_date: datetime | None = None
    interview_notes: str | None = None
    offer_details: dict[str, Any] | None = None


class PlacementCandidateRanking(APIModel):
    registration_id: UUID
    student_id: UUID
    student_name: str
    student_email: str
    stage: str
    match_score: float
    deterministic_score: float
    semantic_score: float
    verification_bonus: float
    matched_skills: list[str]
    missing_skills: list[str]
    registered_at: datetime
    interview_date: datetime | None = None
    offer_details: dict[str, Any] | None = None


# =========================================================================
# Live Industry Projects & Extended Challenges Contracts
# =========================================================================

class ProjectApplicationCreate(APIModel):
    challenge_id: UUID
    team_members: list[str] = Field(default_factory=list)
    submission_notes: str | None = None


class ProjectApplicationResponse(APIModel):
    id: UUID
    challenge_id: UUID
    challenge_title: str
    student_id: UUID
    team_members: list[str]
    status: str
    submission_url: str | None = None
    submission_notes: str | None = None
    feedback: str | None = None
    score_or_grade: str | None = None
    applied_at: datetime


# =========================================================================
# Phase 1 & Phase 2 Institution Decision-Support Portal Contracts
# =========================================================================

class DepartmentDetailAnalytics(APIModel):
    department: str
    total_students: int
    verified_skills_average: float
    assessment_completion_rate: float
    average_readiness: float
    internship_participation_rate: float
    internship_completion_rate: float
    placement_eligibility_rate: float
    placement_conversion_rate: float
    active_applications: int
    top_verified_skills: list[dict[str, Any]]
    top_technical_gaps: list[dict[str, Any]]
    top_soft_skill_gaps: list[dict[str, Any]]
    curriculum_vs_industry_demand: list[dict[str, Any]]
    learning_participation: dict[str, Any]
    faculty_industry_engagement: dict[str, Any]
    recommended_actions: list[str]


class CohortSummaryItem(APIModel):
    cohort_id: str
    cohort_name: str
    department: str
    graduation_year: str | int
    readiness_band: str
    total_students: int
    average_readiness: float
    assessment_completion_pct: float
    verified_skills_average: float
    internship_participation_pct: float
    placement_eligibility_pct: float
    placement_conversion_pct: float
    active_learning_enrollment: int
    critical_skill_gaps: list[str]


class CohortAnalyticsResponse(APIModel):
    total_cohorts: int
    total_students_monitored: int
    cohorts: list[CohortSummaryItem]


class InterventionRecommendation(APIModel):
    skill: str
    skill_cluster: str
    industry_demand_index: float
    student_supply_index: float
    gap_severity: str
    affected_student_count: int
    affected_departments: list[str]
    recommended_courses: list[dict[str, Any]]
    recommended_workshops: list[dict[str, Any]]
    recommended_mentorship: list[dict[str, Any]]


class InterventionPlanCreate(APIModel):
    title: str = Field(min_length=3, max_length=255)
    skill_cluster: str = Field(min_length=2, max_length=120)
    department: str = "All"
    target_students_count: int = 0
    baseline_supply_index: float = 0.0
    target_supply_index: float = 80.0
    selected_learning_programs: list[str] = Field(default_factory=list)
    selected_workshops: list[str] = Field(default_factory=list)
    selected_mentorship: list[str] = Field(default_factory=list)
    start_date: datetime | None = None
    target_date: datetime | None = None
    status: str = "draft"
    notes: str | None = None


class InterventionPlanUpdate(APIModel):
    title: str | None = None
    target_students_count: int | None = None
    target_supply_index: float | None = None
    selected_learning_programs: list[str] | None = None
    selected_workshops: list[str] | None = None
    selected_mentorship: list[str] | None = None
    start_date: datetime | None = None
    target_date: datetime | None = None
    status: str | None = None
    notes: str | None = None


class InterventionPlanResponse(APIModel):
    id: UUID
    institution_id: UUID | None = None
    title: str
    skill_cluster: str
    department: str
    target_students_count: int
    baseline_supply_index: float
    target_supply_index: float
    selected_learning_programs: list[str]
    selected_workshops: list[str]
    selected_mentorship: list[str]
    start_date: datetime | None = None
    target_date: datetime | None = None
    status: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class InternshipMonitoringOverview(APIModel):
    eligible_students: int
    applicants: int
    selected_students: int
    active_internships: int
    completed_internships: int
    completion_rate: float
    mentor_feedback_completion_rate: float
    ppo_conversions: int
    ppo_conversion_rate: float
    by_department: list[dict[str, Any]]
    by_graduation_year: list[dict[str, Any]]
    by_opportunity_type: list[dict[str, Any]]
    by_industry: list[dict[str, Any]]
    by_skill_cluster: list[dict[str, Any]]


class PlacementMonitoringOverview(APIModel):
    eligible_students: int
    applications: int
    shortlisted: int
    interviews_scheduled: int
    offers_extended: int
    placements_secured: int
    conversion_rate: float
    average_readiness: float
    average_compatibility: float
    top_placement_skill_gaps: list[dict[str, Any]]
    top_recruiting_skill_demand: list[dict[str, Any]]
    by_department: list[dict[str, Any]]
    by_role: list[dict[str, Any]]
    by_company: list[dict[str, Any]]
    by_graduation_year: list[dict[str, Any]]


class FacultyEngagementOverview(APIModel):
    total_participating_faculty: int
    active_faculty_internships: int
    active_industrial_training: int
    active_fdps: int
    research_collaborations: int
    consultancy_projects: int
    workshops_guest_lectures: int
    total_research_grant_value: float
    active_industry_partners_count: int
    by_department: list[dict[str, Any]]
    by_opportunity_type: list[dict[str, Any]]
    by_industry_partner: list[dict[str, Any]]
    by_status: list[dict[str, Any]]


class CurriculumRecommendationItem(APIModel):
    id: str
    skill_area: str
    industry_demand_index: float
    student_supply_index: float
    gap_size: float
    gap_severity: str
    departments_affected: list[str]
    recommended_modules: list[str]
    suggested_labs: list[str]
    bootcamp_tracks: list[str]
    linked_intervention_id: str | None = None


class IndustryPartnerSummary(APIModel):
    partner_name: str
    domain: str
    partner_types: list[str]
    internships_posted: int
    students_selected: int
    placements_offered: int
    learning_programs_count: int
    faculty_engagements_count: int
    research_collaborations_count: int
    status: str


class IndustryPartnershipOverview(APIModel):
    total_partners: int
    internship_partners: int
    placement_partners: int
    training_partners: int
    research_partners: int
    mentorship_partners: int
    partners: list[IndustryPartnerSummary]


class IndustryPartnerDetail(APIModel):
    partner_name: str
    domain: str
    partner_overview: str
    student_engagements: list[dict[str, Any]]
    faculty_engagements: list[dict[str, Any]]
    posted_opportunities: list[dict[str, Any]]
    placement_drives: list[dict[str, Any]]
    research_and_consultancy: list[dict[str, Any]]
    outcome_metrics: dict[str, Any]


class CourseEffectivenessMetric(APIModel):
    course_id: str
    title: str
    category: str
    provider: str
    enrolled_count: int
    completed_count: int
    completion_rate: float
    targeted_skills: list[str]
    baseline_readiness_avg: float
    post_completion_readiness_avg: float
    readiness_gain: float
    placement_correlation_rate: float
    department_participation: list[dict[str, Any]]


class LearningEffectivenessOverview(APIModel):
    total_enrolled: int
    total_completed: int
    overall_completion_rate: float
    average_readiness_gain: float
    courses: list[CourseEffectivenessMetric]


class AtRiskCohortGroup(APIModel):
    risk_category: str
    severity: str
    affected_students_count: int
    department: str
    graduation_year: str | int
    key_signals: list[str]
    recommended_action: str


class AtRiskCohortSummary(APIModel):
    total_at_risk_students: int
    risk_groups: list[AtRiskCohortGroup]


class ActionPlanCreate(APIModel):
    title: str = Field(min_length=3, max_length=255)
    action_type: str = Field(min_length=2, max_length=64)
    related_department: str = "All"
    source_insight: str = Field(min_length=5)
    priority: str = "medium"
    owner: str = "Dean of Academics"
    target_date: datetime | None = None
    status: str = "planned"
    linked_intervention_id: UUID | None = None
    outcome_notes: str | None = None


class ActionPlanUpdate(APIModel):
    title: str | None = None
    priority: str | None = None
    owner: str | None = None
    target_date: datetime | None = None
    status: str | None = None
    outcome_notes: str | None = None


class ActionPlanResponse(APIModel):
    id: UUID
    institution_id: UUID | None = None
    title: str
    action_type: str
    related_department: str
    source_insight: str
    priority: str
    owner: str
    target_date: datetime | None = None
    status: str
    linked_intervention_id: UUID | None = None
    outcome_notes: str | None = None
    created_at: datetime
    updated_at: datetime


class InstitutionAlertItem(APIModel):
    id: str
    alert_type: str
    severity: str
    title: str
    message: str
    department: str | None = None
    target_tab: str
    action_label: str


class InstitutionAlertsResponse(APIModel):
    alerts: list[InstitutionAlertItem]


class CollaborationRelationshipItem(APIModel):
    id: str
    industry_partner: str
    faculty_lead: str
    faculty_department: str
    student_team_or_cohort: str
    initiative_title: str
    initiative_type: str
    status: str
    outcome_metric: str


class CollaborationRelationshipsResponse(APIModel):
    total_collaborations: int
    relationships: list[CollaborationRelationshipItem]


class InstitutionReportResponse(APIModel):
    report_type: str
    report_title: str
    generated_at: datetime
    columns: list[str]
    rows: list[dict[str, Any]]
    csv_export_url: str | None = None


# =============================================================================
# FACULTY VIDEO LECTURES & DISCOVERY SCHEMAS
# =============================================================================

class FacultyVideoCreate(APIModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(default="", max_length=5000)
    video_url: str = Field(min_length=5, max_length=2048)
    thumbnail_url: str | None = Field(default=None, max_length=2048)
    duration_minutes: int = Field(default=30, ge=1, le=600)
    subject: str = Field(default="General", max_length=128)
    department: str = Field(default="Computer Science", max_length=128)
    skills_covered: list[str] = Field(default_factory=list)
    notes_markdown: str | None = None
    is_published: bool = True


class FacultyVideoUpdate(APIModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    description: str | None = None
    video_url: str | None = None
    thumbnail_url: str | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    subject: str | None = None
    department: str | None = None
    skills_covered: list[str] | None = None
    notes_markdown: str | None = None
    is_published: bool | None = None


class FacultyVideoResponse(APIModel):
    id: UUID
    faculty_id: UUID
    faculty_name: str
    faculty_institution: str
    faculty_designation: str
    title: str
    description: str
    video_url: str
    thumbnail_url: str | None = None
    duration_minutes: int
    subject: str
    department: str
    skills_covered: list[str]
    notes_markdown: str | None = None
    views_count: int
    is_published: bool
    created_at: datetime


class FacultyVideoListResponse(APIModel):
    total: int
    items: list[FacultyVideoResponse]
    faculty_names: list[str]
    subjects: list[str]
    institutions: list[str] = Field(default_factory=list)


# Faculty Training & Workshop Planner
class TrainingRecommendationResponse(APIModel):
    title: str
    why_recommended: str
    target_students: str
    target_skill: str
    gap_percentage: float
    suggested_duration_days: int
    estimated_participants: int
    recommended_trainer: str
    recommended_trainer_org: str
    infrastructure_needed: list[str]
    estimated_cost: float
    suggested_collaborators: list[str]
    action_cta: str = "Plan training"


class TrainingProgramCreateRequest(APIModel):
    title: str = Field(min_length=3, max_length=255)
    objective: str = Field(min_length=10, max_length=5000)
    program_type: Literal["Training Program", "Hands-on Workshop", "FDP", "Industry Talk", "Certification Program", "Placement Preparation"] = "Hands-on Workshop"
    target_cohort: str = Field(default="Department cohort", min_length=2, max_length=160)
    target_department: str = Field(default="Computer Science & Engineering", min_length=2, max_length=120)
    target_year: str = Field(default="3rd & 4th Year", min_length=2, max_length=64)
    target_skill: str = Field(default="Industry Readiness", min_length=2, max_length=500)
    expected_participants: int = Field(default=60, ge=1, le=5000)
    prerequisites: list[str] = Field(default_factory=list, max_length=30)
    trainer_type: Literal["Internal Faculty", "External Expert", "Industry Professional", "Professional Society", "Freelance Trainer"] = "External Expert"
    trainer_name: str | None = Field(default=None, max_length=200)
    trainer_organization: str | None = Field(default=None, max_length=255)
    expert_id: UUID | None = None
    infrastructure_requirements: list[str] = Field(default_factory=list, max_length=30)
    lab_systems_required: int = Field(default=0, ge=0, le=5000)
    lab_systems_available: int = Field(default=0, ge=0, le=5000)
    budget_breakdown: dict[str, float] = Field(default_factory=dict)
    confirmed_funding: float = Field(default=0, ge=0, le=1_000_000_000)
    start_date: datetime | None = None
    end_date: datetime | None = None

    @field_validator("budget_breakdown")
    @classmethod
    def validate_budget(cls, value: dict[str, float]) -> dict[str, float]:
        if len(value) > 30 or any(amount < 0 or amount > 1_000_000_000 for amount in value.values()):
            raise ValueError("budget items must be non-negative and within supported limits")
        return value


class TrainingOutcomeCreateRequest(APIModel):
    skill_name: str = Field(min_length=2, max_length=120)
    pre_score: float = Field(ge=0, le=100)
    post_score: float = Field(ge=0, le=100)
    cohort_name: str | None = Field(default=None, max_length=200)
    registered_count: int | None = Field(default=None, ge=0, le=5000)
    attendance_count: int = Field(default=0, ge=0, le=5000)
    completion_count: int | None = Field(default=None, ge=0, le=5000)
    feedback_rating: float = Field(default=0, ge=0, le=5)


class TrainingProgramUpdateRequest(APIModel):
    status: Literal["draft", "planned", "registration_open", "in_progress", "completed", "cancelled"] | None = None
    preparation_tasks: list[dict[str, Any]] | None = Field(default=None, max_length=30)
    confirmed_funding: float | None = Field(default=None, ge=0, le=1_000_000_000)
    campaign_metrics: dict[str, int] | None = None


class TrainingOutcomeResponse(APIModel):
    id: UUID
    training_id: UUID
    skill_name: str
    cohort_name: str | None = None
    pre_readiness_score: float
    post_readiness_score: float
    improvement_percentage: float
    attendance_count: int
    feedback_rating: float
    evidence_records_created: int
    created_at: datetime


class TrainingProgramResponse(APIModel):
    id: UUID
    faculty_id: UUID
    title: str
    objective: str
    program_type: str
    target_cohort: str
    target_department: str
    target_year: str
    target_skill: str
    target_skills: list[str]
    expected_participants: int
    prerequisites: list[str]
    trainer_type: str
    trainer_name: str | None = None
    trainer_organization: str | None = None
    expert_id: UUID | None = None
    infrastructure_requirements: list[str]
    infrastructure_comparison: list[dict[str, Any]]
    capacity_diagnostic: dict[str, Any] | None = None
    budget_breakdown: dict[str, float]
    total_estimated_budget: float
    confirmed_funding: float
    funding_gap: float
    start_date: datetime | None = None
    end_date: datetime | None = None
    notice_period_days: int
    notice_status: Literal["GOOD", "TIGHT", "CRITICAL"]
    preparation_tasks: list[dict[str, Any]]
    marketing_kit: dict[str, str]
    campaign_metrics: dict[str, int]
    execution_metrics: dict[str, Any]
    status: str
    outcomes: list[TrainingOutcomeResponse]
    created_at: datetime
    updated_at: datetime


class TrainingProgramListResponse(APIModel):
    total: int
    items: list[TrainingProgramResponse]


class FacultyMemberContributionSummary(APIModel):
    faculty_id: UUID | None = None
    faculty_name: str
    faculty_institution: str
    faculty_designation: str
    department: str
    total_videos: int
    total_views: int
    avg_views_per_video: float
    skills_taught: list[str] = Field(default_factory=list)
    value_score: float
    value_rank: int
    value_tier: str
    latest_upload_at: datetime | None = None
    videos: list[FacultyVideoResponse] = Field(default_factory=list)


class InstitutionFacultyVideosResponse(APIModel):
    institution_name: str
    total_videos: int
    total_faculty_contributors: int
    total_video_views: int
    avg_views_per_faculty: float
    top_faculty_contributor: str | None = None
    faculty_contributions: list[FacultyMemberContributionSummary] = Field(default_factory=list)
    all_videos: list[FacultyVideoResponse] = Field(default_factory=list)


# =============================================================================
# AUTOMATED GITHUB PROJECT ASSESSMENT CONTRACTS
# =============================================================================

class ProjectAssessmentCreateRequest(APIModel):
    student_id: UUID | None = None
    project_title: str = Field(min_length=2, max_length=255)
    repository_url: str = Field(min_length=10, max_length=2048)
    question_count: int = Field(default=5, ge=1, le=20)


class ProjectAssessmentCategoryResponse(APIModel):
    id: UUID
    category_name: str
    score: int
    feedback: str


class ProjectAssessmentQuestionItem(APIModel):
    id: str
    question: str
    options: list[str]
    category: str = "Technical Implementation"
    difficulty: str = "medium"
    correct_answer: str | None = None
    explanation: str | None = None
    student_selected_option: str | None = None
    is_correct: bool | None = None


class ProjectAssessmentQuestionsUpdateRequest(APIModel):
    questions: list[ProjectAssessmentQuestionItem]


class ProjectAssessmentAnswerSubmitRequest(APIModel):
    answers: dict[str, str]


class ProjectAssessmentResponse(APIModel):
    id: UUID
    student_id: UUID | None = None
    recruiter_id: UUID
    candidate_name: str | None = None
    candidate_email: str | None = None
    candidate_university: str | None = None
    candidate_github_username: str | None = None
    student_name: str | None = None
    student_email: str | None = None
    student_university: str | None = None
    project_title: str
    repository_url: str
    repository_provider: str = "github"
    status: str
    overall_score: int = 0
    assessment_summary: str | None = None
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    repository_metadata: dict[str, Any] = Field(default_factory=dict)
    questions: list[ProjectAssessmentQuestionItem] = Field(default_factory=list)
    questions_count: int = 0
    student_answers: dict[str, str] = Field(default_factory=dict)
    is_shortlisted: bool = False
    shortlist_notes: str | None = None
    error_message: str | None = None
    category_scores: list[ProjectAssessmentCategoryResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class ProjectAssessmentSummaryResponse(APIModel):
    id: UUID
    student_id: UUID | None = None
    candidate_name: str | None = None
    candidate_email: str | None = None
    candidate_university: str | None = None
    student_name: str | None = None
    student_email: str | None = None
    student_university: str | None = None
    project_title: str
    repository_url: str
    repository_provider: str = "github"
    status: str
    overall_score: int = 0
    questions_count: int = 0
    is_shortlisted: bool = False
    technologies: list[str] = Field(default_factory=list)
    created_at: datetime
    completed_at: datetime | None = None


class ProjectAssessmentListResponse(APIModel):
    total: int
    items: list[ProjectAssessmentResponse]


class ProjectAssessmentShortlistRequest(APIModel):
    is_shortlisted: bool
    shortlist_notes: str | None = None


class CandidateOptionResponse(APIModel):
    id: UUID
    student_id: UUID | None = None
    full_name: str
    email: str
    university: str | None = None
    github_username: str | None = None


# =============================================================================
# INSTITUTION FACULTY RECRUITMENT & INTERVIEW CONTRACTS
# =============================================================================

class InstitutionFacultyJobCreate(APIModel):
    title: str = Field(min_length=3, max_length=255)
    department: str = Field(min_length=2, max_length=128)
    designation: str = Field(min_length=2, max_length=128)
    employment_type: str = Field(default="Full-time", max_length=64)
    min_experience_years: int = Field(default=3, ge=0, le=50)
    qualification_required: str = Field(default="Ph.D. or Master's in relevant field", max_length=255)
    skills_required: list[str] = Field(default_factory=list)
    research_areas: list[str] = Field(default_factory=list)
    salary_range_lpa: str = Field(default="Competitive", max_length=128)
    location: str = Field(default="Campus", max_length=255)
    openings_count: int = Field(default=1, ge=1, le=100)
    deadline: datetime | None = None
    description: str = Field(default="", max_length=10000)
    responsibilities: list[str] = Field(default_factory=list)
    benefits: list[str] = Field(default_factory=list)
    status: str = Field(default="open", max_length=32)


class InstitutionFacultyJobUpdate(APIModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    department: str | None = None
    designation: str | None = None
    employment_type: str | None = None
    min_experience_years: int | None = Field(default=None, ge=0, le=50)
    qualification_required: str | None = None
    skills_required: list[str] | None = None
    research_areas: list[str] | None = None
    salary_range_lpa: str | None = None
    location: str | None = None
    openings_count: int | None = Field(default=None, ge=1, le=100)
    deadline: datetime | None = None
    description: str | None = None
    responsibilities: list[str] | None = None
    benefits: list[str] | None = None
    status: str | None = None


class InstitutionFacultyJobResponse(APIModel):
    id: UUID
    institution_id: UUID
    institution_name: str
    title: str
    department: str
    designation: str
    employment_type: str
    min_experience_years: int
    qualification_required: str
    skills_required: list[str]
    research_areas: list[str]
    salary_range_lpa: str
    location: str
    openings_count: int
    deadline: datetime | None = None
    description: str
    responsibilities: list[str]
    benefits: list[str]
    status: str
    created_at: datetime
    updated_at: datetime
    applications_count: int = 0
    has_applied: bool = False
    my_application_status: str | None = None


class InstitutionFacultyJobListResponse(APIModel):
    total: int
    items: list[InstitutionFacultyJobResponse]
    departments: list[str] = Field(default_factory=list)
    designations: list[str] = Field(default_factory=list)
    institutions: list[str] = Field(default_factory=list)


class FacultyJobApplicationCreate(APIModel):
    job_id: UUID
    statement_of_purpose: str = Field(min_length=10, max_length=10000)
    research_statement: str | None = Field(default=None, max_length=10000)
    teaching_philosophy: str | None = Field(default=None, max_length=10000)
    current_institution: str = Field(default="", max_length=255)
    current_designation: str = Field(default="", max_length=128)
    years_of_experience: int = Field(default=0, ge=0, le=60)
    notice_period_days: int = Field(default=30, ge=0, le=365)
    cv_url: str | None = Field(default=None, max_length=2048)


class FacultyJobApplicationResponse(APIModel):
    id: UUID
    job_id: UUID
    faculty_id: UUID
    status: str
    statement_of_purpose: str
    research_statement: str | None = None
    teaching_philosophy: str | None = None
    current_institution: str
    current_designation: str
    years_of_experience: int
    notice_period_days: int
    cv_url: str | None = None
    interview_details: dict[str, Any] = Field(default_factory=dict)
    applied_at: datetime
    updated_at: datetime
    faculty_name: str | None = None
    faculty_email: str | None = None
    faculty_department: str | None = None
    faculty_designation: str | None = None
    faculty_research_areas: list[str] = Field(default_factory=list)
    job_title: str | None = None
    institution_name: str | None = None
    department: str | None = None
    designation: str | None = None


class FacultyJobApplicationListResponse(APIModel):
    total: int
    items: list[FacultyJobApplicationResponse]


class InterviewScheduleRequest(APIModel):
    scheduled_at: datetime
    mode: str = Field(default="online", max_length=32)  # online, offline
    meeting_link: str | None = Field(default=None, max_length=2048)
    venue: str | None = Field(default=None, max_length=255)
    panel_members: list[str] = Field(default_factory=list)
    instructions: str | None = Field(default=None, max_length=5000)


class InterviewDecisionRequest(APIModel):
    status: str = Field(min_length=2, max_length=40)  # offered, rejected, shortlisted, interview_scheduled
    rating: float | None = Field(default=None, ge=1.0, le=5.0)
    feedback: str | None = Field(default=None, max_length=5000)
    notes: str | None = Field(default=None, max_length=5000)
    offer_details: dict[str, Any] | None = None


# =============================================================================
# ASSESSMENT PROCTORING & KEYBOARD TRACKING SCHEMAS
# =============================================================================

class ProctoringViolationEventCreate(APIModel):
    event_type: str = Field(min_length=2, max_length=80)
    severity: str = Field(default="LOW", max_length=32)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    question_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = Field(default_factory=dict)
    snapshot_url: str | None = None


ProctoringEventCreate = ProctoringViolationEventCreate


class ProctoringEventsBatchRequest(APIModel):
    session_id: str | UUID
    events: list[ProctoringViolationEventCreate] = Field(default_factory=list)


class ProctoringKeyboardMetricsCreate(APIModel):
    session_id: str | UUID
    question_id: str | None = None
    wpm: int = Field(default=0, ge=0)
    avg_dwell_time_ms: float = Field(default=0.0, ge=0.0)
    avg_flight_time_ms: float = Field(default=0.0, ge=0.0)
    cadence_variance: float = Field(default=0.0, ge=0.0)
    rhythm_consistency: float = Field(default=100.0, ge=0.0, le=100.0)
    keystrokes_count: int = Field(default=0, ge=0)
    backspace_count: int = Field(default=0, ge=0)
    delete_count: int = Field(default=0, ge=0)
    edit_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    bulk_insertions_count: int = Field(default=0, ge=0)
    paste_attempts_count: int = Field(default=0, ge=0)
    restricted_shortcuts_count: int = Field(default=0, ge=0)
    macro_pattern_score: float = Field(default=0.0, ge=0.0, le=100.0)
    idle_duration_seconds: float = Field(default=0.0, ge=0.0)


class ProctoringEvidenceUploadRequest(APIModel):
    session_id: str | UUID
    event_type: str = Field(min_length=2, max_length=80)
    question_id: str | None = None
    snapshot_data: str = Field(min_length=10)  # Base64 data URI or image URL
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProctoringSessionStartRequest(APIModel):
    assessment_id: str | UUID | None = None
    project_assessment_id: str | UUID | None = None
    settings: dict[str, Any] = Field(default_factory=dict)


class ProctoringSessionEndRequest(APIModel):
    status: str = Field(default="completed")
    final_notes: str | None = None


class ProctoringSessionResponse(APIModel):
    id: str | UUID
    student_id: UUID
    assessment_id: str | UUID | None = None
    project_assessment_id: str | UUID | None = None
    status: str
    start_time: datetime
    end_time: datetime | None = None
    integrity_score: float
    risk_level: str
    total_violations: int
    settings: dict[str, Any] = Field(default_factory=dict)


class ProctoringViolationItem(APIModel):
    id: str | UUID
    event_type: str
    severity: str
    confidence: float
    question_id: str | None = None
    timestamp: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)
    snapshot_url: str | None = None


class ProctoringSnapshotItem(APIModel):
    id: str | UUID
    event_type: str
    question_id: str | None = None
    snapshot_data: str
    timestamp: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProctoringKeyboardSummary(APIModel):
    wpm: int = 0
    avg_dwell_time_ms: float = 0.0
    avg_flight_time_ms: float = 0.0
    cadence_variance: float = 0.0
    rhythm_consistency: float = 100.0
    keystrokes_count: int = 0
    backspace_count: int = 0
    delete_count: int = 0
    edit_ratio: float = 0.0
    bulk_insertions_count: int = 0
    paste_attempts_count: int = 0
    restricted_shortcuts_count: int = 0
    macro_pattern_score: float = 0.0
    idle_duration_seconds: float = 0.0


class ProctoringReportResponse(APIModel):
    session_id: str | UUID
    student_id: UUID
    candidate_name: str | None = None
    candidate_email: str | None = None
    assessment_id: str | UUID | None = None
    assessment_title: str | None = None
    status: str
    start_time: datetime
    end_time: datetime | None = None
    integrity_score: float
    risk_level: str
    total_violations: int
    tab_switches_count: int = 0
    fullscreen_exits_count: int = 0
    window_blurs_count: int = 0
    face_violations_count: int = 0
    gaze_violations_count: int = 0
    audio_violations_count: int = 0
    paste_attempts_count: int = 0
    devtools_suspected_count: int = 0
    typing_anomalies_count: int = 0
    keyboard_metrics: ProctoringKeyboardSummary = Field(default_factory=ProctoringKeyboardSummary)
    events: list[ProctoringViolationItem] = Field(default_factory=list)
    snapshots: list[ProctoringSnapshotItem] = Field(default_factory=list)



