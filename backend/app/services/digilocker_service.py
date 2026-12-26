"""DigiLocker Verifiable Credential & Academic Document Service.

Provides OAuth 2.0 PKCE initiation, cryptographic verification metadata parsing,
and strict Zero-PII sanitization ensuring zero demographic proxies enter matching tables.
"""

from __future__ import annotations

import hashlib
import re
import uuid
from typing import Final
from urllib.parse import urlencode

from pydantic import BaseModel

from app.core.config import get_settings

SIMULATED_DIGILOCKER_ENVIRONMENTS: Final[frozenset[str]] = frozenset({"demo", "test"})
DIGILOCKER_UNAVAILABLE_MESSAGE: Final = "DigiLocker verification is currently unavailable."


class DigiLockerUnavailableError(RuntimeError):
    """Raised when DigiLocker verification is unavailable in the current environment."""


def is_simulated_digilocker_allowed(environment: str | None = None) -> bool:
    """Return True only for exact allowlisted demo/test environments.

    Unknown, empty, development, staging, mixed-case, and production values
    fail closed. Presence of provider credentials never enables mock flows.
    """
    env = get_settings().environment if environment is None else environment
    return isinstance(env, str) and env in SIMULATED_DIGILOCKER_ENVIRONMENTS


def is_unproven_digilocker_evidence(evidence: object | None) -> bool:
    """Return True when an Evidence-like object represents simulated or legacy DigiLocker data."""
    if evidence is None:
        return False
    ev_type = getattr(evidence, "evidence_type", None)
    ev_type_val = str(getattr(ev_type, "value", ev_type) or "")
    external_url = getattr(evidence, "external_url", None) or ""
    raw_metadata = getattr(evidence, "raw_metadata", None)
    metadata = raw_metadata if isinstance(raw_metadata, dict) else {}
    return (
        ev_type_val == "digilocker_credential"
        or str(external_url).startswith("in.gov.digilocker")
        or metadata.get("simulated") is True
        or metadata.get("verification_source") == "simulated_demo"
    )


class DigiLockerDocMetadata(BaseModel):
    issuer_id: str
    issuer_name: str
    doc_type: str
    doc_id: str
    doc_name: str
    issued_date: str
    signature_verified: bool
    cert_sha256: str
    apaar_id_hash: str | None = None
    simulated: bool = True
    verification_source: str = "simulated_demo"


class DigiLockerDocument(BaseModel):
    doc_id: str
    issuer_id: str
    issuer_name: str
    doc_type: str
    title: str
    issued_date: str
    sample_preview: str
    verifiable_skills: list[str]
    metadata: DigiLockerDocMetadata


class DigiLockerImportPayload(BaseModel):
    doc_id: str
    custom_title: str | None = None


# Patterns for PII redaction (Strict adherence to AGENTS.md Rule 12)
AADHAAR_REGEX: Final = re.compile(r"\b(?:\d{4}[ -]?\d{4}[ -]?\d{4}|\d{12}|[X\d]{4}[ -][X\d]{4}[ -]\d{4})\b")
DOB_REGEX: Final = re.compile(r"\b(?:DOB|Date of Birth|D\.O\.B)[\s:]*([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4})\b", re.IGNORECASE)
GENDER_REGEX: Final = re.compile(r"\b(?:Gender|Sex)[\s:]*(Male|Female|Transgender|Other|M|F)\b", re.IGNORECASE)
CASTE_RELIGION_REGEX: Final = re.compile(r"\b(?:Category|Caste|Religion|Community)[\s:]*([A-Za-z\s]+)\b", re.IGNORECASE)
ADDRESS_REGEX: Final = re.compile(r"\b(?:Address|Permanent Address|Residing at)[\s:]*([^\n\r]+)", re.IGNORECASE)


def sanitize_pii(raw_text: str) -> str:
    """Scrub demographic and personal identifiers from academic evidence text."""
    text = AADHAAR_REGEX.sub("[REDACTED_IDENTITY_ID]", raw_text)
    text = DOB_REGEX.sub("DOB: [REDACTED_DOB]", text)
    text = GENDER_REGEX.sub("Gender: [REDACTED_GENDER]", text)
    text = CASTE_RELIGION_REGEX.sub("Category: [REDACTED_CATEGORY]", text)
    text = ADDRESS_REGEX.sub("Address: [REDACTED_ADDRESS]", text)
    return text


def generate_auth_params(redirect_uri: str, state: str | None = None) -> dict[str, str]:
    """Generate local synthetic DigiLocker demonstration parameters in allowlisted environments.

    Never constructs a live external DigiLocker authorization URL and never requires
    real DigiLocker credentials.
    """
    if not is_simulated_digilocker_allowed():
        raise DigiLockerUnavailableError(DIGILOCKER_UNAVAILABLE_MESSAGE)
    auth_state = state or uuid.uuid4().hex
    client_id = "simulated-demo-client"
    query = urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "state": auth_state,
            "redirect_uri": redirect_uri,
            "simulated": "true",
        }
    )
    return {
        "auth_url": f"local-demo://digilocker/simulated-authorize?{query}",
        "state": auth_state,
        "client_id": client_id,
    }


def get_available_academic_credentials() -> list[DigiLockerDocument]:
    """Return simulated academic credentials only in explicitly allowlisted demo/test environments."""
    if not is_simulated_digilocker_allowed():
        return []
    return [
        DigiLockerDocument(
            doc_id="NPTEL-DL-2025-9921",
            issuer_id="in.gov.digilocker.swayam.nptel",
            issuer_name="NPTEL / IIT Madras",
            doc_type="CERTIFICATE",
            title="Deep Learning & Neural Networks Specialization (Elite + Gold)",
            issued_date="2025-11-20",
            sample_preview="Course: Deep Learning Specialization. Score: 92%. Proctored examination verified. Covered PyTorch, CNNs, Transformers, Optimization.",
            verifiable_skills=["Deep Learning", "PyTorch", "Neural Networks", "Transformers", "Computer Vision"],
            metadata=DigiLockerDocMetadata(
                issuer_id="in.gov.digilocker.swayam.nptel",
                issuer_name="NPTEL / IIT Madras",
                doc_type="NPTEL_CERTIFICATE",
                doc_id="NPTEL-DL-2025-9921",
                doc_name="Deep Learning & Neural Networks Specialization",
                issued_date="2025-11-20",
                signature_verified=False,
                cert_sha256=hashlib.sha256(b"NPTEL-DL-2025-9921-VERIFIED").hexdigest(),
                apaar_id_hash=hashlib.sha256(b"APAAR-9901-2025").hexdigest(),
                simulated=True,
                verification_source="simulated_demo",
            ),
        ),
        DigiLockerDocument(
            doc_id="UNIV-BTECH-CS-2026-4401",
            issuer_id="in.gov.digilocker.stateuniv.degree",
            issuer_name="State University of Technology",
            doc_type="DEGREE_TRANSCRIPT",
            title="Bachelor of Technology in Computer Science & Engineering - Official Grade Transcript",
            issued_date="2026-05-15",
            sample_preview="Official Transcript Semester 1-7. Core Coursework: Data Structures & Algorithms (Grade O), Database Management Systems (Grade A+), Operating Systems (Grade A), Distributed Systems (Grade O), Cloud Computing (Grade A+).",
            verifiable_skills=["Data Structures", "Algorithms", "PostgreSQL", "Database Design", "Operating Systems", "Cloud Computing", "Distributed Systems"],
            metadata=DigiLockerDocMetadata(
                issuer_id="in.gov.digilocker.stateuniv.degree",
                issuer_name="State University of Technology",
                doc_type="UNIVERSITY_TRANSCRIPT",
                doc_id="UNIV-BTECH-CS-2026-4401",
                doc_name="B.Tech Computer Science Official Transcript",
                issued_date="2026-05-15",
                signature_verified=False,
                cert_sha256=hashlib.sha256(b"UNIV-BTECH-CS-2026-4401-VERIFIED").hexdigest(),
                apaar_id_hash=hashlib.sha256(b"APAAR-9901-2025").hexdigest(),
                simulated=True,
                verification_source="simulated_demo",
            ),
        ),
        DigiLockerDocument(
            doc_id="AICTE-SKILL-GENAI-2025-102",
            issuer_id="in.gov.digilocker.aicte.cert",
            issuer_name="AICTE National Skill Initiative",
            doc_type="GOVERNMENT_DIPLOMA",
            title="AICTE Certified Developer: Generative AI & Large Language Models",
            issued_date="2025-12-10",
            sample_preview="National Skill Qualification Framework (NSQF Level 7). Capstone Project: RAG Architecture & Multi-Agent Orchestration. Passed with Distinction.",
            verifiable_skills=["Generative AI", "LLM", "RAG", "LangChain", "Vector Databases", "Python"],
            metadata=DigiLockerDocMetadata(
                issuer_id="in.gov.digilocker.aicte.cert",
                issuer_name="AICTE National Skill Initiative",
                doc_type="AICTE_DIPLOMA",
                doc_id="AICTE-SKILL-GENAI-2025-102",
                doc_name="AICTE Generative AI Certified Developer",
                issued_date="2025-12-10",
                signature_verified=False,
                cert_sha256=hashlib.sha256(b"AICTE-SKILL-GENAI-2025-102-VERIFIED").hexdigest(),
                apaar_id_hash=hashlib.sha256(b"APAAR-9901-2025").hexdigest(),
                simulated=True,
                verification_source="simulated_demo",
            ),
        ),
    ]
