"""Question Bank Management, Versioning, CSV Import, LLM Generation, and Replenishment."""

from __future__ import annotations

import csv
import io
import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.aptitude import (
    AptitudeCategory,
    AptitudeCompanyPattern,
    AptitudeQuestion,
    AptitudeQuestionImportJob,
    AptitudeQuestionOption,
    AptitudeQuestionReport,
    AptitudeQuestionValidationResult,
    AptitudeQuestionVersion,
    AptitudeTopic,
    QuestionSource,
)
from app.models.domain import AuditLog
from app.services.aptitude_generators import GeneratedQuestion
from app.services.aptitude_generators_extended import generate_balanced_batch
from app.services.aptitude_providers import (
    sync_aptitude_api,
    sync_deepmind_math_local,
    sync_gsm8k_dataset,
    sync_opentdb,
    sync_quizapi,
)
from app.services.aptitude_taxonomy import (
    APTITUDE_TAXONOMY,
    DEFAULT_COMPANY_PATTERNS,
    DEFAULT_QUESTION_SOURCES,
)
from app.services.aptitude_validator import validate_question_candidate

logger = logging.getLogger(__name__)


async def ensure_taxonomy_and_registries(session: AsyncSession) -> tuple[dict[str, AptitudeCategory], dict[str, AptitudeTopic], dict[str, QuestionSource]]:
    """Idempotently ensure the 5 categories, 90 topics, sources, and company patterns exist."""
    cat_map: dict[str, AptitudeCategory] = {
        c.slug: c for c in (await session.scalars(select(AptitudeCategory))).all()
    }
    topic_map: dict[str, AptitudeTopic] = {
        t.slug: t for t in (await session.scalars(select(AptitudeTopic))).all()
    }
    source_map: dict[str, QuestionSource] = {
        s.slug: s for s in (await session.scalars(select(QuestionSource))).all()
    }

    for cat_slug, cat_name, cat_desc, order, topics in APTITUDE_TAXONOMY:
        cat = cat_map.get(cat_slug)
        if cat is None:
            cat = AptitudeCategory(
                slug=cat_slug, name=cat_name, description=cat_desc, display_order=order, is_active=True
            )
            session.add(cat)
            await session.flush()
            cat_map[cat_slug] = cat
        for t_idx, (t_slug, t_name, subtopics) in enumerate(topics, start=1):
            if t_slug not in topic_map:
                topic = AptitudeTopic(
                    category_id=cat.id,
                    slug=t_slug,
                    name=t_name,
                    subtopics=subtopics,
                    display_order=t_idx,
                    is_active=True,
                )
                session.add(topic)
                await session.flush()
                topic_map[t_slug] = topic

    for src_data in DEFAULT_QUESTION_SOURCES:
        if src_data["slug"] not in source_map:
            src = QuestionSource(**src_data)
            session.add(src)
            await session.flush()
            source_map[src.slug] = src

    existing_companies = {
        p.slug for p in (await session.scalars(select(AptitudeCompanyPattern))).all()
    }
    for pat in DEFAULT_COMPANY_PATTERNS:
        if pat["slug"] not in existing_companies:
            session.add(
                AptitudeCompanyPattern(
                    slug=pat["slug"],
                    company_name=pat["company_name"],
                    assessment_type=pat["assessment_type"],
                    is_verified=False,
                    is_enabled=False,
                )
            )
    await session.flush()
    return cat_map, topic_map, source_map


def _snapshot_question(q: AptitudeQuestion) -> dict[str, Any]:
    return {
        "prompt": q.prompt,
        "code_snippet": q.code_snippet,
        "code_language": q.code_language,
        "chart_spec": q.chart_spec,
        "difficulty": q.difficulty,
        "question_type": q.question_type,
        "status": q.status,
        "correct_answer": q.correct_answer,
        "explanation": q.explanation,
        "options": [
            {"option_key": o.option_key, "label": o.label, "is_correct": o.is_correct}
            for o in (q.options or [])
        ],
    }


async def ingest_generated_question(
    session: AsyncSession,
    candidate: GeneratedQuestion,
    *,
    cat_map: dict[str, AptitudeCategory],
    topic_map: dict[str, AptitudeTopic],
    source_map: dict[str, QuestionSource],
    created_by_role: str | None = None,
    created_by_id: uuid.UUID | None = None,
    force_status: str | None = None,
) -> tuple[AptitudeQuestion | None, str]:
    """Validate and persist a question candidate. Returns (question_or_none, outcome_tag)."""
    cat = cat_map.get(candidate.category_slug)
    topic = topic_map.get(candidate.topic_slug)
    src = source_map.get(candidate.source_slug)
    if cat is None or topic is None:
        return None, "rejected"

    trusted = candidate.source_slug in (
        "python-generator",
        "deepmind-math-local",
        "curated-internal",
        "faculty-author",
        "huggingface-gsm8k",
        "open-trivia-db",
    )
    outcome = await validate_question_candidate(
        session,
        category_slug=candidate.category_slug,
        topic_slug=candidate.topic_slug,
        difficulty=candidate.difficulty,
        question_type=candidate.question_type,
        prompt=candidate.prompt,
        options=candidate.options,
        correct_answer=candidate.correct_answer,
        explanation=candidate.explanation,
        license_name=src.license_name if src else "Internal",
        source_slug=candidate.source_slug,
        trusted_deterministic=trusted,
        estimated_seconds=candidate.estimated_seconds,
        concept_tags=candidate.concept_tags,
        code_snippet=candidate.code_snippet,
        chart_spec=candidate.chart_spec,
    )
    if outcome.is_duplicate:
        return None, "duplicate"
    if outcome.status == "rejected":
        return None, "rejected"

    final_status = force_status if force_status in ("draft", "pending_review", "approved") else outcome.status
    q = AptitudeQuestion(
        category_id=cat.id,
        topic_id=topic.id,
        subtopic=candidate.subtopic,
        difficulty=candidate.difficulty,
        question_type=candidate.question_type,
        status=final_status,
        prompt=candidate.prompt,
        code_snippet=candidate.code_snippet,
        code_language=candidate.code_language,
        chart_spec=candidate.chart_spec,
        correct_answer=candidate.correct_answer,
        numerical_tolerance=candidate.numerical_tolerance,
        explanation=candidate.explanation,
        alternative_methods=candidate.alternative_methods,
        shortcut_methods=candidate.shortcut_methods,
        concept_tags=candidate.concept_tags,
        estimated_seconds=candidate.estimated_seconds,
        source_id=src.id if src else None,
        source_url=candidate.extra.get("source_url") or (src.base_url if src else None),
        license_name=src.license_name if src else "Internal",
        attribution_text=src.attribution_text if src else "",
        generation_method=candidate.template_slug,
        generation_params=candidate.generation_params,
        exact_hash=outcome.exact_hash,
        content_hash=outcome.content_hash,
        verified_for_proctored=candidate.verified_for_proctored and final_status == "approved",
        version=1,
        created_by_role=created_by_role,
        created_by_id=created_by_id,
    )
    session.add(q)
    await session.flush()

    for idx, (opt_key, label, is_correct) in enumerate(candidate.options):
        session.add(
            AptitudeQuestionOption(
                question_id=q.id,
                option_key=opt_key,
                label=label,
                is_correct=is_correct,
                display_order=idx,
            )
        )
    for st in outcome.stages:
        session.add(
            AptitudeQuestionValidationResult(
                question_id=q.id, stage=st.stage, passed=st.passed, details=st.details
            )
        )
    await session.flush()
    return q, "created"


class LLMGeneratedItem(BaseModel):
    prompt: str = Field(min_length=25, max_length=2500)
    category_slug: str
    topic_slug: str
    subtopic: str = "Competitive Placement"
    difficulty: int = Field(ge=1, le=5)
    question_type: str = "mcq"
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=40, max_length=3000)
    alternative_methods: list[str] = Field(default_factory=list)
    shortcut_methods: list[str] = Field(default_factory=list)
    estimated_seconds: int = Field(default=90, ge=30, le=300)
    concept_tags: list[str] = Field(min_length=1)
    difficulty_justification: str = Field(min_length=15, max_length=600)


async def generate_llm_questions_batch(
    session: AsyncSession,
    *,
    category_slug: str,
    topic_slug: str,
    difficulty: int,
    count: int = 3,
    actor_id: uuid.UUID | None = None,
) -> AptitudeQuestionImportJob:
    """Generate original questions asynchronously via configured Gemini/Groq API with strict Pydantic validation."""
    settings = get_settings()
    cat_map, topic_map, source_map = await ensure_taxonomy_and_registries(session)
    llm_source = source_map.get("llm-generator")

    job = AptitudeQuestionImportJob(
        source_id=llm_source.id if llm_source else None,
        job_type="llm_generation",
        status="running",
        requested_count=count,
        created_by_id=actor_id,
        started_at=datetime.now(UTC),
    )
    session.add(job)
    await session.flush()

    if not settings.gemini_api_key and not settings.groq_api_key:
        job.status = "failed"
        job.error_message = "No LLM provider API key configured (GEMINI_API_KEY or GROQ_API_KEY)."
        job.completed_at = datetime.now(UTC)
        await session.flush()
        return job

    today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    used_today = int(
        (
            await session.scalar(
                select(func.coalesce(func.sum(AptitudeQuestionImportJob.created_count), 0)).where(
                    AptitudeQuestionImportJob.job_type == "llm_generation",
                    AptitudeQuestionImportJob.created_at >= today_start,
                )
            )
        )
        or 0
    )
    if used_today + count > settings.aptitude_llm_generation_daily_budget:
        job.status = "failed"
        job.error_message = "Daily LLM question generation budget reached."
        job.completed_at = datetime.now(UTC)
        await session.flush()
        return job

    system_prompt = (
        f"Generate {count} ORIGINAL university-level competitive placement aptitude MCQ questions strictly as a JSON array. "
        f"Benchmark Conceptual Rigor ONLY (do NOT reproduce proprietary items): TCS NQT Advanced, Infosys, Accenture, CAT, GRE, AMCAT, CoCubes. "
        f"category_slug MUST be '{category_slug}', topic_slug MUST be '{topic_slug}', target difficulty={difficulty} (1=Beginner, 2=Easy, 3=Medium, 4=Hard, 5=Expert). "
        "REQUIREMENTS:\n"
        "- Multi-step reasoning combining 2+ concepts, hidden constraints, or reverse solving for difficulty >= 3 (NEVER inflate difficulty using bigger numbers alone).\n"
        "- Original varied engineering/business/analytical scenarios; NO repetitive phrasing, NO trivial definitions, NO psychometric/personality questions.\n"
        "- Exactly 4 unique, tight, plausible options where distractors reflect realistic student mistakes (wrong denominator, off-by-one, missed condition, sign error).\n"
        "- NO 'all of the above' / 'none of the above' shortcuts.\n"
        "- Detailed step-by-step explanation, alternative_methods, shortcut_methods, concept_tags, estimated_seconds (30-300), and difficulty_justification explaining steps/constraints/distractors.\n"
        "JSON object schema per item: prompt, category_slug, topic_slug, subtopic, difficulty, question_type ('mcq'), "
        "options (4 unique strings), correct_index (0-3), explanation, alternative_methods (string array), "
        "shortcut_methods (string array), estimated_seconds (int), concept_tags (string array), difficulty_justification (string)."
    )

    raw_text = ""
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            if settings.gemini_api_key:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{settings.extraction_model}:generateContent",
                    headers={"x-goog-api-key": settings.gemini_api_key},
                    json={
                        "contents": [{"parts": [{"text": system_prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
                    },
                )
                resp.raise_for_status()
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            else:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                    json={
                        "model": settings.groq_extraction_model,
                        "messages": [{"role": "user", "content": system_prompt}],
                        "temperature": 0.4,
                    },
                )
                resp.raise_for_status()
                raw_text = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(raw_text)
        items = parsed if isinstance(parsed, list) else parsed.get("questions", [])
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as exc:
        job.status = "failed"
        job.error_message = f"LLM generation failed: {type(exc).__name__}"
        job.completed_at = datetime.now(UTC)
        await session.flush()
        return job

    created = dups = rejected = 0
    for raw_item in items[:count]:
        try:
            validated = LLMGeneratedItem.model_validate(raw_item)
        except ValidationError:
            rejected += 1
            continue
        keys = ["A", "B", "C", "D"]
        opts = [(keys[i], lbl.strip(), i == validated.correct_index) for i, lbl in enumerate(validated.options)]
        cand = GeneratedQuestion(
            category_slug=validated.category_slug,
            topic_slug=validated.topic_slug,
            subtopic=validated.subtopic,
            difficulty=validated.difficulty,
            question_type="mcq",
            prompt=validated.prompt.strip(),
            options=opts,
            correct_answer={"key": keys[validated.correct_index], "value": validated.options[validated.correct_index]},
            explanation=validated.explanation.strip(),
            alternative_methods=validated.alternative_methods,
            shortcut_methods=validated.shortcut_methods,
            concept_tags=validated.concept_tags,
            estimated_seconds=validated.estimated_seconds,
            template_slug="llm-generated-v2",
            generation_params={
                "prompt_version": "v2-competitive",
                "difficulty_justification": validated.difficulty_justification,
            },
            source_slug="llm-generator",
            verified_for_proctored=False,
        )
        # LLM questions always route to pending_review until verified
        _q, tag = await ingest_generated_question(
            session,
            cand,
            cat_map=cat_map,
            topic_map=topic_map,
            source_map=source_map,
            created_by_role="llm",
            created_by_id=actor_id,
            force_status="pending_review",
        )
        if tag == "created":
            created += 1
        elif tag == "duplicate":
            dups += 1
        else:
            rejected += 1

    job.status = "completed" if created > 0 else "partial"
    job.created_count = created
    job.duplicate_count = dups
    job.rejected_count = rejected
    job.completed_at = datetime.now(UTC)
    await session.flush()
    return job


async def run_question_replenishment(
    session: AsyncSession,
    *,
    batch_per_run: int = 20,
    run_external_providers: bool = True,
) -> dict[str, Any]:
    """Automated background replenishment detecting under-populated topics."""
    cat_map, topic_map, source_map = await ensure_taxonomy_and_registries(session)
    created = dups = rejected = 0
    provider_reports: list[dict[str, Any]] = []

    if run_external_providers:
        for res in [
            await sync_aptitude_api(session, limit=8),
            await sync_gsm8k_dataset(session, limit=8),
            await sync_opentdb(session, limit=8),
            await sync_quizapi(session, limit=8),
            sync_deepmind_math_local(count=6),
        ]:
            p_created = 0
            for cand in res.questions:
                _q, tag = await ingest_generated_question(
                    session, cand, cat_map=cat_map, topic_map=topic_map, source_map=source_map
                )
                if tag == "created":
                    created += 1
                    p_created += 1
                elif tag == "duplicate":
                    dups += 1
                else:
                    rejected += 1
            provider_reports.append(
                {
                    "source": res.source_slug,
                    "fetched": len(res.questions),
                    "created": p_created,
                    "skipped": res.skipped_reason,
                    "errors": res.errors,
                }
            )

    # Always replenish with competitive multi-step generators + balanced fallback across all 5 categories
    from app.services.aptitude_generators_competitive import (
        generate_competitive_quant_logic_di,
    )
    from app.services.aptitude_generators_expert import generate_expert_expansion_batch
    from app.services.aptitude_verbal_tech_bank import (
        generate_competitive_verbal_and_tech,
    )

    per_cat = max(4, batch_per_run // 5)
    generated = [
        *generate_competitive_quant_logic_di(per_template=max(4, per_cat // 3)),
        *generate_expert_expansion_batch(per_template=max(4, per_cat // 3)),
        *generate_competitive_verbal_and_tech(),
        *generate_balanced_batch(per_category=max(2, per_cat // 4)),
    ]
    for cand in generated:
        _q, tag = await ingest_generated_question(
            session, cand, cat_map=cat_map, topic_map=topic_map, source_map=source_map
        )
        if tag == "created":
            created += 1
        elif tag == "duplicate":
            dups += 1
        else:
            rejected += 1

    job = AptitudeQuestionImportJob(
        job_type="replenishment",
        status="completed",
        requested_count=batch_per_run,
        created_count=created,
        duplicate_count=dups,
        rejected_count=rejected,
        metadata_json={"providers": provider_reports},
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )
    session.add(job)
    await session.flush()
    return {
        "job_id": str(job.id),
        "created": created,
        "duplicates": dups,
        "rejected": rejected,
        "providers": provider_reports,
    }


async def preview_or_import_csv(
    session: AsyncSession,
    csv_text: str,
    *,
    commit: bool,
    actor_id: uuid.UUID,
    actor_role: str,
) -> dict[str, Any]:
    """Validate and optionally commit bulk CSV aptitude question imports."""
    cat_map, topic_map, source_map = await ensure_taxonomy_and_registries(session)
    reader = csv.DictReader(io.StringIO(csv_text))
    rows_preview: list[dict[str, Any]] = []
    created = dups = rejected = 0

    for idx, row in enumerate(reader, start=1):
        if idx > 500:
            break
        prompt = str(row.get("prompt") or "").strip()
        cat_slug = str(row.get("category_slug") or "").strip()
        topic_slug = str(row.get("topic_slug") or "").strip()
        try:
            difficulty = int(row.get("difficulty") or 2)
        except ValueError:
            difficulty = 0
        q_type = str(row.get("question_type") or "mcq").strip().lower()
        explanation = str(row.get("explanation") or "").strip()
        correct_key = str(row.get("correct_key") or "A").strip().upper()
        opts: list[tuple[str, str, bool]] = []
        if q_type in ("mcq", "multi_select"):
            for key, col in [("A", "option_a"), ("B", "option_b"), ("C", "option_c"), ("D", "option_d")]:
                val = str(row.get(col) or "").strip()
                if val:
                    opts.append((key, val, key in correct_key.split(",")))
            correct_payload: dict[str, Any] = {"key": correct_key}
        elif q_type == "true_false":
            is_true = correct_key in ("TRUE", "T", "1", "A")
            opts = [("true", "True", is_true), ("false", "False", not is_true)]
            correct_payload = {"key": "true" if is_true else "false"}
        else:
            try:
                num_val = float(row.get("correct_value") or "nan")
            except ValueError:
                num_val = float("nan")
            correct_payload = {"value": num_val}

        if not commit:
            rows_preview.append(
                {
                    "row": idx,
                    "prompt": prompt[:120],
                    "category_slug": cat_slug,
                    "topic_slug": topic_slug,
                    "difficulty": difficulty,
                    "question_type": q_type,
                    "valid": bool(prompt and cat_slug in cat_map and topic_slug in topic_map and 1 <= difficulty <= 5),
                }
            )
            continue

        cand = GeneratedQuestion(
            category_slug=cat_slug,
            topic_slug=topic_slug,
            subtopic=str(row.get("subtopic") or "Imported")[:120],
            difficulty=difficulty,
            question_type=q_type,
            prompt=prompt,
            options=opts,
            correct_answer=correct_payload,
            explanation=explanation,
            alternative_methods=[],
            shortcut_methods=[],
            concept_tags=[topic_slug],
            estimated_seconds=60,
            template_slug="csv-import",
            generation_params={"row": idx},
            source_slug="faculty-author",
            verified_for_proctored=False,
        )
        _q, tag = await ingest_generated_question(
            session,
            cand,
            cat_map=cat_map,
            topic_map=topic_map,
            source_map=source_map,
            created_by_role=actor_role,
            created_by_id=actor_id,
            force_status="pending_review",
        )
        if tag == "created":
            created += 1
        elif tag == "duplicate":
            dups += 1
        else:
            rejected += 1

    if commit:
        session.add(
            AptitudeQuestionImportJob(
                job_type="csv_import",
                status="completed",
                requested_count=created + dups + rejected,
                created_count=created,
                duplicate_count=dups,
                rejected_count=rejected,
                created_by_id=actor_id,
                started_at=datetime.now(UTC),
                completed_at=datetime.now(UTC),
            )
        )
        session.add(
            AuditLog(
                actor_id=actor_id,
                action="aptitude_csv_import",
                entity_type="aptitude_question_import",
                details={"actor_role": actor_role, "created": created, "duplicates": dups, "rejected": rejected},
            )
        )
        await session.flush()

    return {
        "committed": commit,
        "preview": rows_preview,
        "created": created,
        "duplicates": dups,
        "rejected": rejected,
    }


async def update_question_with_version(
    session: AsyncSession,
    question_id: uuid.UUID,
    updates: dict[str, Any],
    *,
    actor_id: uuid.UUID,
    actor_role: str,
    change_note: str = "",
) -> AptitudeQuestion:
    q = await session.scalar(
        select(AptitudeQuestion)
        .where(AptitudeQuestion.id == question_id)
        .options(selectinload(AptitudeQuestion.options))
    )
    if q is None:
        raise LookupError("Question not found")

    session.add(
        AptitudeQuestionVersion(
            question_id=q.id,
            version=q.version,
            snapshot=_snapshot_question(q),
            change_note=change_note[:255],
            created_by_id=actor_id,
        )
    )
    for field in ("prompt", "explanation", "difficulty", "status", "verified_for_proctored", "subtopic"):
        if field in updates and updates[field] is not None:
            setattr(q, field, updates[field])
    if updates.get("status") == "approved":
        q.reviewed_by_id = actor_id
        q.reviewed_at = datetime.now(UTC)
    q.version += 1

    session.add(
        AuditLog(
            actor_id=actor_id,
            action="aptitude_question_updated",
            entity_type="aptitude_question",
            entity_id=q.id,
            details={"actor_role": actor_role, "version": q.version, "status": q.status},
        )
    )
    await session.flush()
    return q


async def list_open_reports(session: AsyncSession) -> list[AptitudeQuestionReport]:
    return list(
        (
            await session.scalars(
                select(AptitudeQuestionReport)
                .order_by(AptitudeQuestionReport.created_at.desc())
                .limit(100)
            )
        ).all()
    )


async def get_question_bank_stats(session: AsyncSession) -> dict[str, Any]:
    total = int((await session.scalar(select(func.count(AptitudeQuestion.id)))) or 0)
    approved = int(
        (await session.scalar(select(func.count(AptitudeQuestion.id)).where(AptitudeQuestion.status == "approved")))
        or 0
    )
    cat_rows = (
        await session.execute(
            select(AptitudeCategory.name, AptitudeCategory.slug, func.count(AptitudeQuestion.id))
            .outerjoin(
                AptitudeQuestion,
                (AptitudeQuestion.category_id == AptitudeCategory.id) & (AptitudeQuestion.status == "approved"),
            )
            .group_by(AptitudeCategory.name, AptitudeCategory.slug)
        )
    ).all()
    diff_rows = (
        await session.execute(
            select(AptitudeQuestion.difficulty, func.count(AptitudeQuestion.id))
            .where(AptitudeQuestion.status == "approved")
            .group_by(AptitudeQuestion.difficulty)
            .order_by(AptitudeQuestion.difficulty)
        )
    ).all()
    src_rows = (
        await session.execute(
            select(QuestionSource.slug, QuestionSource.name, QuestionSource.is_enabled, func.count(AptitudeQuestion.id))
            .outerjoin(AptitudeQuestion, AptitudeQuestion.source_id == QuestionSource.id)
            .group_by(QuestionSource.slug, QuestionSource.name, QuestionSource.is_enabled)
        )
    ).all()
    status_rows = (
        await session.execute(
            select(AptitudeQuestion.status, func.count(AptitudeQuestion.id)).group_by(AptitudeQuestion.status)
        )
    ).all()
    covered_topics = int(
        (
            await session.scalar(
                select(func.count(func.distinct(AptitudeQuestion.topic_id))).where(
                    AptitudeQuestion.status == "approved"
                )
            )
        )
        or 0
    )
    total_topics = int((await session.scalar(select(func.count(AptitudeTopic.id)))) or 0)
    return {
        "total_questions": total,
        "approved_questions": approved,
        "target_questions": 5000,
        "category_target": 1000,
        "topics_covered": covered_topics,
        "total_topics": total_topics,
        "by_category": [
            {"name": name, "slug": slug, "approved": int(cnt), "target": 1000}
            for name, slug, cnt in cat_rows
        ],
        "by_difficulty": [{"difficulty": int(d), "count": int(cnt)} for d, cnt in diff_rows],
        "by_source": [
            {"slug": slug, "name": name, "is_enabled": bool(en), "count": int(cnt)}
            for slug, name, en, cnt in src_rows
        ],
        "by_status": {st: int(cnt) for st, cnt in status_rows},
    }


async def toggle_question_source(
    session: AsyncSession, source_id: uuid.UUID, is_enabled: bool, *, actor_id: uuid.UUID, actor_role: str
) -> QuestionSource:
    src = await session.get(QuestionSource, source_id)
    if src is None:
        raise LookupError("Question source not found")
    src.is_enabled = is_enabled
    if is_enabled:
        src.consecutive_failures = 0
        src.circuit_open_until = None
    session.add(
        AuditLog(
            actor_id=actor_id,
            action="aptitude_source_toggled",
            entity_type="aptitude_question_source",
            entity_id=src.id,
            details={"actor_role": actor_role, "slug": src.slug, "is_enabled": is_enabled},
        )
    )
    await session.flush()
    return src


async def get_question_versions(session: AsyncSession, question_id: uuid.UUID) -> list[AptitudeQuestionVersion]:
    return list(
        (
            await session.scalars(
                select(AptitudeQuestionVersion)
                .where(AptitudeQuestionVersion.question_id == question_id)
                .order_by(AptitudeQuestionVersion.version.desc())
            )
        ).all()
    )


async def audit_and_reclassify_question_bank(
    session: AsyncSession,
    *,
    archive_excess_elementary: bool = True,
    max_d1_ratio: float = 0.06,
    max_d2_ratio: float = 0.12,
) -> dict[str, Any]:
    """Audit every approved question using the 7-factor difficulty classifier.

    - Reclassifies provisional difficulty when declared difficulty deviates from inferred complexity.
    - Preserves questions referenced by historical student attempts (never deletes rows).
    - Archives weak elementary / trivial-explanation items or excess D1/D2 items only when unattempted.
    """
    from app.models.aptitude import AptitudeResponse
    from app.services.aptitude_difficulty import classify_question_difficulty

    cat_by_id = {c.id: c.slug for c in (await session.scalars(select(AptitudeCategory))).all()}
    topic_by_id = {t.id: t.slug for t in (await session.scalars(select(AptitudeTopic))).all()}
    src_by_id = {s.id: s.slug for s in (await session.scalars(select(QuestionSource))).all()}
    attempted_qids = set((await session.scalars(select(AptitudeResponse.question_id).distinct())).all())

    rows = list(
        (
            await session.scalars(
                select(AptitudeQuestion)
                .where(AptitudeQuestion.status == "approved")
                .options(selectinload(AptitudeQuestion.options))
            )
        ).all()
    )
    before_diff: dict[int, int] = {d: 0 for d in range(1, 6)}
    reclassified = 0
    archived_weak = 0
    flagged_counts: dict[str, int] = {}

    for q in rows:
        before_diff[q.difficulty] = before_diff.get(q.difficulty, 0) + 1
        cat_slug = cat_by_id.get(q.category_id, "")
        topic_slug = topic_by_id.get(q.topic_id, "")
        src_slug = src_by_id.get(q.source_id, "") if q.source_id else ""
        opts = [(o.option_key, o.label, o.is_correct) for o in (q.options or [])]
        assessment = classify_question_difficulty(
            category_slug=cat_slug,
            topic_slug=topic_slug,
            question_type=q.question_type,
            prompt=q.prompt,
            options=opts,
            explanation=q.explanation or "",
            estimated_seconds=q.estimated_seconds or 60,
            concept_tags=list(q.concept_tags or []),
            code_snippet=q.code_snippet,
            chart_spec=q.chart_spec,
            declared_difficulty=q.difficulty,
        )
        for flag in assessment.quality_flags:
            key = flag.split(":")[0]
            flagged_counts[key] = flagged_counts.get(key, 0) + 1

        new_diff = assessment.provisional_difficulty
        # Keep supplementary datasets strictly foundational/moderate
        if src_slug == "open-trivia-db":
            new_diff = min(2, new_diff)
        elif src_slug == "huggingface-gsm8k":
            new_diff = min(3, new_diff) if assessment.reasoning_steps >= 4 else min(2, new_diff)

        if new_diff != q.difficulty:
            q.difficulty = new_diff
            reclassified += 1

        # Archive strictly weak/trivial unattempted items (preserve attempted history forever)
        if (
            archive_excess_elementary
            and q.id not in attempted_qids
            and src_slug == "open-trivia-db"
            and "weak_explanation" in assessment.quality_flags
        ):
            q.status = "archived"
            archived_weak += 1

    await session.flush()

    # After reclassification, trim excess unattempted D1/D2 above target ratios only if archive requested
    active = list(
        (await session.scalars(select(AptitudeQuestion).where(AptitudeQuestion.status == "approved"))).all()
    )
    archived_excess = 0
    if archive_excess_elementary and active:
        target_total = len(active)
        for lvl, cap_ratio in ((1, max_d1_ratio), (2, max_d2_ratio)):
            lvl_rows = [q for q in active if q.difficulty == lvl]
            cap_count = max(25, int(target_total * cap_ratio))
            if len(lvl_rows) > cap_count:
                removable = [q for q in lvl_rows if q.id not in attempted_qids and not q.verified_for_proctored]
                if len(removable) < (len(lvl_rows) - cap_count):
                    removable = [q for q in lvl_rows if q.id not in attempted_qids]
                for q in removable[: len(lvl_rows) - cap_count]:
                    q.status = "archived"
                    archived_excess += 1
        await session.flush()

    after_rows = list(
        (await session.scalars(select(AptitudeQuestion.difficulty).where(AptitudeQuestion.status == "approved"))).all()
    )
    after_diff: dict[int, int] = {d: 0 for d in range(1, 6)}
    for d in after_rows:
        after_diff[d] = after_diff.get(d, 0) + 1

    return {
        "audited_count": len(rows),
        "reclassified_count": reclassified,
        "archived_weak_count": archived_weak,
        "archived_excess_elementary_count": archived_excess,
        "before_difficulty": before_diff,
        "after_difficulty": after_diff,
        "flagged_counts": flagged_counts,
    }


async def safe_replenishment_tick(session: AsyncSession) -> None:
    """Non-fatal periodic replenishment helper invoked by extraction_worker."""
    settings = get_settings()
    if not settings.aptitude_replenishment_enabled:
        return
    try:
        approved_count = int(
            (await session.scalar(select(func.count(AptitudeQuestion.id)).where(AptitudeQuestion.status == "approved")))
            or 0
        )
        if approved_count < 5000:
            await run_question_replenishment(session, batch_per_run=50, run_external_providers=False)
            await session.commit()
    except (SQLAlchemyError, RuntimeError, ValueError) as exc:
        logger.warning("aptitude_replenishment_tick_failed", extra={"error": str(exc)})
        await session.rollback()
