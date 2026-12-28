"""Six-stage Aptitude Question Validation Pipeline.

Stages:
1. Schema Validation
2. Deterministic Answer Verification (no eval)
3. Duplicate Detection (exact hash, canonical hash, optional cosine similarity)
4. Content Quality & Anti-Psychometric Screening
5. License & Provenance Verification
6. Approval Routing
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.aptitude import AptitudeQuestion, AptitudeQuestionEmbedding
from app.services.aptitude_difficulty import (
    DifficultyAssessment,
    classify_question_difficulty,
)
from app.services.aptitude_taxonomy import (
    FORBIDDEN_PSYCHOMETRIC_TERMS,
    topic_lookup_map,
)
from app.services.embeddings import cosine_similarity

ALLOWED_TYPES = {"mcq", "multi_select", "numerical", "true_false"}


def canonicalize_text(text: str) -> str:
    lowered = text.casefold()
    stripped = re.sub(r"[^a-z0-9\s]", " ", lowered)
    return " ".join(stripped.split())


def exact_question_hash(prompt: str, options: list[tuple[str, str, bool]] | list[str]) -> str:
    opt_text = "|".join(o[1] if isinstance(o, tuple) else str(o) for o in options)
    return hashlib.sha256(f"{prompt.strip()}||{opt_text}".encode()).hexdigest()


def canonical_question_hash(prompt: str, topic_slug: str) -> str:
    return hashlib.sha256(f"{topic_slug}||{canonicalize_text(prompt)}".encode()).hexdigest()


@dataclass(frozen=True)
class ValidationStageReport:
    stage: str
    passed: bool
    details: dict[str, Any]


@dataclass(frozen=True)
class PipelineValidationOutcome:
    approved: bool
    status: str  # approved, pending_review, rejected
    stages: list[ValidationStageReport]
    exact_hash: str
    content_hash: str
    is_duplicate: bool = False
    difficulty_assessment: DifficultyAssessment | None = None


async def validate_question_candidate(
    session: AsyncSession,
    *,
    category_slug: str,
    topic_slug: str,
    difficulty: int,
    question_type: str,
    prompt: str,
    options: list[tuple[str, str, bool]],
    correct_answer: dict[str, Any],
    explanation: str,
    license_name: str,
    source_slug: str,
    trusted_deterministic: bool = False,
    candidate_embedding: list[float] | None = None,
    exclude_question_id: Any = None,
    estimated_seconds: int = 60,
    concept_tags: list[str] | None = None,
    code_snippet: str | None = None,
    chart_spec: dict[str, Any] | None = None,
) -> PipelineValidationOutcome:
    stages: list[ValidationStageReport] = []
    tmap = topic_lookup_map()
    e_hash = exact_question_hash(prompt, options)
    c_hash = canonical_question_hash(prompt, topic_slug)

    # Stage 1: Schema Validation
    s1_errors: list[str] = []
    if topic_slug not in tmap:
        s1_errors.append(f"Unknown topic slug: {topic_slug}")
    elif tmap[topic_slug] != category_slug:
        s1_errors.append(f"Topic {topic_slug} does not belong to {category_slug}")
    if difficulty < 1 or difficulty > 5:
        s1_errors.append("Difficulty must be between 1 and 5")
    if question_type not in ALLOWED_TYPES:
        s1_errors.append(f"Unsupported question type: {question_type}")
    if len(prompt.strip()) < 10:
        s1_errors.append("Prompt is too short")
    if question_type in ("mcq", "multi_select"):
        if len(options) < 2 or len(options) > 6:
            s1_errors.append("MCQ/multi_select requires 2 to 6 options")
        labels = [lbl.strip().casefold() for _k, lbl, _ok in options]
        if len(set(labels)) != len(labels):
            s1_errors.append("Duplicate answer options detected")
    elif question_type == "true_false" and len(options) != 2:
        s1_errors.append("True/False requires exactly 2 options")
    stages.append(ValidationStageReport("schema", not s1_errors, {"errors": s1_errors}))

    # Stage 2: Deterministic Answer Verification
    s2_errors: list[str] = []
    if question_type == "mcq":
        correct_count = sum(1 for _k, _l, ok in options if ok)
        if correct_count != 1:
            s2_errors.append(f"MCQ must have exactly 1 correct option (found {correct_count})")
        ans_key = correct_answer.get("key")
        if ans_key and not any(k == ans_key and ok for k, _l, ok in options):
            s2_errors.append("correct_answer.key does not match option is_correct flag")
    elif question_type == "multi_select":
        if sum(1 for _k, _l, ok in options if ok) < 1:
            s2_errors.append("multi_select requires at least 1 correct option")
    elif question_type == "true_false":
        if sum(1 for _k, _l, ok in options if ok) != 1:
            s2_errors.append("true_false must have exactly 1 correct option")
    elif question_type == "numerical":
        val = correct_answer.get("value")
        if not isinstance(val, int | float) or not math.isfinite(float(val)):
            s2_errors.append("Numerical question requires a finite numeric correct_answer.value")
    stages.append(ValidationStageReport("answer_verification", not s2_errors, {"errors": s2_errors}))

    # Stage 3: Duplicate Detection
    s3_dup = False
    s3_reason = ""
    existing_exact = await session.scalar(
        select(AptitudeQuestion.id).where(AptitudeQuestion.content_hash == c_hash)
    )
    if existing_exact is not None and str(existing_exact) != str(exclude_question_id):
        s3_dup = True
        s3_reason = "canonical_hash_match"
    elif candidate_embedding:
        settings = get_settings()
        threshold = settings.aptitude_duplicate_similarity_threshold
        emb_rows = (await session.scalars(select(AptitudeQuestionEmbedding).limit(300))).all()
        for row in emb_rows:
            if exclude_question_id and str(row.question_id) == str(exclude_question_id):
                continue
            sim = cosine_similarity(candidate_embedding, list(row.embedding))
            if sim >= threshold:
                s3_dup = True
                s3_reason = f"semantic_similarity:{sim:.3f}"
                break
    stages.append(
        ValidationStageReport("duplicate_detection", not s3_dup, {"duplicate": s3_dup, "reason": s3_reason})
    )

    # Stage 4: Content Quality, Difficulty Classification & Anti-Psychometric Screening
    s4_errors: list[str] = []
    combined_lower = f"{prompt} {explanation}".casefold()
    for term in FORBIDDEN_PSYCHOMETRIC_TERMS:
        if term in combined_lower:
            s4_errors.append(f"Disallowed psychometric/personality term detected: {term}")
    if len(explanation.strip()) < 10 and not trusted_deterministic:
        s4_errors.append("Explanation is required for non-generator questions")
    if difficulty >= 3 and len(explanation.strip()) < 25 and not trusted_deterministic:
        s4_errors.append("Medium/Hard/Expert questions require detailed step-by-step explanations")
    diff_assessment = classify_question_difficulty(
        category_slug=category_slug,
        topic_slug=topic_slug,
        question_type=question_type,
        prompt=prompt,
        options=options,
        explanation=explanation,
        estimated_seconds=estimated_seconds,
        concept_tags=concept_tags,
        code_snippet=code_snippet,
        chart_spec=chart_spec,
        declared_difficulty=difficulty,
    )
    stages.append(
        ValidationStageReport(
            "content_quality",
            not s4_errors,
            {
                "errors": s4_errors,
                "complexity_score": diff_assessment.complexity_score,
                "provisional_difficulty": diff_assessment.provisional_difficulty,
                "reasoning_steps": diff_assessment.reasoning_steps,
                "concept_count": diff_assessment.concept_count,
                "quality_flags": diff_assessment.quality_flags,
            },
        )
    )

    # Stage 5: License & Provenance
    s5_errors: list[str] = []
    if not license_name.strip():
        s5_errors.append("Missing license information")
    if not source_slug.strip():
        s5_errors.append("Missing source identifier")
    stages.append(ValidationStageReport("license_provenance", not s5_errors, {"errors": s5_errors}))

    # Stage 6: Approval Routing
    hard_failed = (
        not stages[0].passed
        or not stages[1].passed
        or not stages[3].passed
        or not stages[4].passed
        or s3_dup
    )
    if hard_failed:
        status = "rejected"
        approved = False
    elif trusted_deterministic or source_slug in (
        "faculty-author",
        "curated-internal",
    ):
        status = "approved"
        approved = True
    elif source_slug in ("huggingface-gsm8k", "open-trivia-db"):
        status = "approved" if "weak_explanation" not in diff_assessment.quality_flags else "pending_review"
        approved = status == "approved"
    else:
        status = "pending_review"
        approved = False

    stages.append(ValidationStageReport("approval_routing", not hard_failed, {"status": status}))
    return PipelineValidationOutcome(
        approved=approved,
        status=status,
        stages=stages,
        exact_hash=e_hash,
        content_hash=c_hash,
        is_duplicate=s3_dup,
        difficulty_assessment=diff_assessment,
    )
