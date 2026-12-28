"""Aptitude Practice, Mock Test Execution, Scoring, and Verified Aptitude Score Service."""

from __future__ import annotations

import random
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.aptitude import (
    AptitudeBookmark,
    AptitudeCategory,
    AptitudeCompanyPattern,
    AptitudeQuestion,
    AptitudeResponse,
    AptitudeSession,
    AptitudeSessionQuestion,
    AptitudeTestConfig,
    AptitudeTopic,
    AptitudeTopicProficiency,
)
from app.models.domain import (
    AuditLog,
    Evidence,
    EvidenceType,
    ExtractionStatus,
    ProctoringRiskLevel,
    ProctoringSession,
    ProctoringSessionStatus,
    Student,
)
from app.schemas.aptitude import (
    AnswerFeedbackOut,
    AptitudeOptionSafeOut,
    AptitudeQuestionReviewOut,
    AptitudeQuestionSafeOut,
    AptitudeSessionOut,
    StartMockTestRequest,
    StartPracticeRequest,
    SubmitAnswerRequest,
)
from app.services.aptitude_learning_service import (
    analyze_mistake,
    schedule_revision_item,
    touch_learning_streak,
    update_topic_proficiency,
)
from app.services.aptitude_taxonomy import DIFFICULTY_LABELS
from app.services.social_notification_service import create_social_notification

SCORED_MODES = {"mock_test", "company_style", "verified_assessment"}


def evaluate_answer(
    question: AptitudeQuestion,
    answer_payload: dict[str, Any] | None,
) -> bool:
    """Authoritative server-side answer evaluation supporting all 4 question types."""
    if not answer_payload:
        return False
    correct = question.correct_answer or {}
    q_type = question.question_type

    if q_type == "mcq" or q_type == "true_false":
        submitted_key = str(answer_payload.get("key") or "").strip().casefold()
        correct_key = str(correct.get("key") or "").strip().casefold()
        if submitted_key and correct_key:
            return submitted_key == correct_key
        submitted_val = str(answer_payload.get("value") or "").strip().casefold()
        correct_val = str(correct.get("value") or "").strip().casefold()
        return bool(submitted_val and correct_val and submitted_val == correct_val)

    if q_type == "multi_select":
        sub_keys = {str(k).strip().casefold() for k in (answer_payload.get("keys") or [])}
        corr_keys = {o.option_key.strip().casefold() for o in question.options if o.is_correct}
        return bool(corr_keys and sub_keys == corr_keys)

    if q_type == "numerical":
        try:
            sub_num = float(answer_payload.get("value"))  # type: ignore[arg-type]
            corr_num = float(correct.get("value"))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return False
        return abs(sub_num - corr_num) <= float(question.numerical_tolerance or 0.01)

    return False


async def _serialize_session(
    session: AsyncSession,
    apt_session: AptitudeSession,
    *,
    include_review: bool = False,
) -> AptitudeSessionOut:
    # Auto-expire timed sessions authoritatively on read
    if (
        apt_session.is_timed
        and apt_session.status == "in_progress"
        and apt_session.expires_at is not None
    ):
        exp = apt_session.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=UTC)
        if datetime.now(UTC) >= exp:
            await finalize_session(session, apt_session.student_id, apt_session.id, timed_out=True)

    sq_rows = list(
        (
            await session.scalars(
                select(AptitudeSessionQuestion)
                .where(AptitudeSessionQuestion.session_id == apt_session.id)
                .order_by(AptitudeSessionQuestion.display_order)
            )
        ).all()
    )
    q_ids = [sq.question_id for sq in sq_rows]
    questions_map: dict[uuid.UUID, AptitudeQuestion] = {}
    if q_ids:
        q_rows = (
            await session.scalars(
                select(AptitudeQuestion)
                .where(AptitudeQuestion.id.in_(q_ids))
                .options(selectinload(AptitudeQuestion.options))
            )
        ).all()
        questions_map = {q.id: q for q in q_rows}

    resp_map = {
        r.question_id: r
        for r in (
            await session.scalars(
                select(AptitudeResponse).where(AptitudeResponse.session_id == apt_session.id)
            )
        ).all()
    }
    bookmarks = {
        b.question_id
        for b in (
            await session.scalars(
                select(AptitudeBookmark).where(AptitudeBookmark.student_id == apt_session.student_id)
            )
        ).all()
    }
    cats = {c.id: c.name for c in (await session.scalars(select(AptitudeCategory))).all()}
    topics = {t.id: t.name for t in (await session.scalars(select(AptitudeTopic))).all()}

    safe_items: list[AptitudeQuestionSafeOut] = []
    review_items: list[AptitudeQuestionReviewOut] = []
    reveal = include_review or apt_session.status in ("submitted", "timed_out")

    for sq in sq_rows:
        q = questions_map.get(sq.question_id)
        if q is None:
            continue
        opt_lookup = {o.option_key: o for o in q.options}
        ordered_keys = sq.option_order or [o.option_key for o in q.options]
        safe_opts = [
            AptitudeOptionSafeOut(option_key=k, label=opt_lookup[k].label)
            for k in ordered_keys
            if k in opt_lookup
        ]
        r = resp_map.get(q.id)
        base_kwargs: dict[str, Any] = {
            "id": q.id,
            "category_id": q.category_id,
            "category_name": cats.get(q.category_id, ""),
            "topic_id": q.topic_id,
            "topic_name": topics.get(q.topic_id, ""),
            "subtopic": q.subtopic,
            "difficulty": q.difficulty,
            "difficulty_label": DIFFICULTY_LABELS.get(q.difficulty, "Medium"),
            "question_type": q.question_type,
            "prompt": q.prompt,
            "code_snippet": q.code_snippet,
            "code_language": q.code_language,
            "chart_spec": q.chart_spec,
            "estimated_seconds": q.estimated_seconds,
            "section_name": sq.section_name,
            "options": safe_opts,
            "is_bookmarked": q.id in bookmarks,
            "saved_answer": r.answer_payload if r else None,
            "marked_for_review": r.marked_for_review if r else False,
            "skipped": r.skipped if r else False,
        }
        safe_items.append(AptitudeQuestionSafeOut(**base_kwargs))
        if reveal:
            review_items.append(
                AptitudeQuestionReviewOut(
                    **base_kwargs,
                    correct_answer=q.correct_answer,
                    explanation=q.explanation,
                    alternative_methods=list(q.alternative_methods or []),
                    shortcut_methods=list(q.shortcut_methods or []),
                    concept_tags=list(q.concept_tags or []),
                    license_name=q.license_name,
                    attribution_text=q.attribution_text,
                    is_correct=r.is_correct if r else None,
                    marks_awarded=r.marks_awarded if r else 0.0,
                    response_time_ms=r.response_time_ms if r else 0,
                    mistake_type=r.mistake_type if r else None,
                    mistake_confidence=r.mistake_confidence if r else None,
                    mistake_note=r.mistake_note if r else None,
                )
            )

    return AptitudeSessionOut(
        id=apt_session.id,
        mode=apt_session.mode,
        title=apt_session.title,
        status=apt_session.status,
        is_timed=apt_session.is_timed,
        duration_seconds=apt_session.duration_seconds,
        positive_marks=apt_session.positive_marks,
        negative_marks=apt_session.negative_marks,
        requires_proctoring=apt_session.requires_proctoring,
        is_verified_assessment=apt_session.is_verified_assessment,
        started_at=apt_session.started_at,
        expires_at=apt_session.expires_at,
        submitted_at=apt_session.submitted_at,
        total_questions=apt_session.total_questions,
        correct_count=apt_session.correct_count,
        incorrect_count=apt_session.incorrect_count,
        skipped_count=apt_session.skipped_count,
        raw_score=apt_session.raw_score,
        max_score=apt_session.max_score,
        percentage=apt_session.percentage,
        total_time_ms=apt_session.total_time_ms,
        verification_status=apt_session.verification_status,
        integrity_review_status=apt_session.integrity_review_status,
        evidence_id=apt_session.evidence_id,
        category_breakdown=apt_session.category_breakdown or {},
        questions=safe_items,
        review_questions=review_items if reveal else [],
    )


async def start_practice_session(
    session: AsyncSession,
    student_id: uuid.UUID,
    payload: StartPracticeRequest,
) -> AptitudeSessionOut:
    stmt = (
        select(AptitudeQuestion)
        .where(AptitudeQuestion.status == "approved")
        .options(selectinload(AptitudeQuestion.options))
    )
    if payload.category_id:
        stmt = stmt.where(AptitudeQuestion.category_id == payload.category_id)
    if payload.topic_id:
        stmt = stmt.where(AptitudeQuestion.topic_id == payload.topic_id)
    if payload.subtopic:
        stmt = stmt.where(AptitudeQuestion.subtopic == payload.subtopic)

    target_diff = payload.difficulty
    if payload.adaptive and payload.topic_id and target_diff is None:
        prof = await session.scalar(
            select(AptitudeTopicProficiency).where(
                AptitudeTopicProficiency.student_id == student_id,
                AptitudeTopicProficiency.topic_id == payload.topic_id,
            )
        )
        target_diff = prof.current_difficulty if prof else 3

    if target_diff is not None and not payload.adaptive:
        stmt = stmt.where(AptitudeQuestion.difficulty == target_diff)

    candidates = list((await session.scalars(stmt.limit(300))).all())

    if payload.filter_mode == "incorrect":
        incorrect_ids = {
            qid
            for qid in (
                await session.scalars(
                    select(AptitudeResponse.question_id).where(
                        AptitudeResponse.student_id == student_id,
                        AptitudeResponse.is_correct.is_(False),
                    )
                )
            ).all()
        }
        candidates = [q for q in candidates if q.id in incorrect_ids]
    elif payload.filter_mode == "unattempted":
        attempted_ids = {
            qid
            for qid in (
                await session.scalars(
                    select(AptitudeResponse.question_id).where(
                        AptitudeResponse.student_id == student_id
                    )
                )
            ).all()
        }
        candidates = [q for q in candidates if q.id not in attempted_ids]

    if not candidates:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "No approved aptitude questions match the selected filters yet.",
        )

    rng = random.Random()
    if payload.adaptive and target_diff is not None:
        candidates.sort(key=lambda q: (abs(q.difficulty - target_diff), rng.random()))
    else:
        rng.shuffle(candidates)

    selected = candidates[: payload.question_count]
    now = datetime.now(UTC)
    duration_s = (
        (payload.duration_minutes * 60)
        if payload.is_timed and payload.duration_minutes
        else (len(selected) * 60 if payload.is_timed else None)
    )
    apt_sess = AptitudeSession(
        student_id=student_id,
        mode="adaptive_practice" if payload.adaptive else "practice",
        title="Adaptive Practice Session" if payload.adaptive else "Topic Practice Session",
        status="in_progress",
        is_timed=payload.is_timed,
        duration_seconds=duration_s,
        expires_at=(now + timedelta(seconds=duration_s)) if duration_s else None,
        total_questions=len(selected),
        max_score=float(len(selected)),
        positive_marks=1.0,
        negative_marks=0.0,
    )
    session.add(apt_sess)
    await session.flush()

    for idx, q in enumerate(selected):
        opt_keys = [o.option_key for o in q.options]
        rng.shuffle(opt_keys)
        session.add(
            AptitudeSessionQuestion(
                session_id=apt_sess.id,
                question_id=q.id,
                question_version=q.version,
                option_order=opt_keys,
                display_order=idx,
            )
        )
    await session.commit()
    return await _serialize_session(session, apt_sess, include_review=False)


async def start_daily_challenge_session(
    session: AsyncSession, student_id: uuid.UUID, question_id: uuid.UUID
) -> AptitudeSessionOut:
    q = await session.scalar(
        select(AptitudeQuestion)
        .where(AptitudeQuestion.id == question_id, AptitudeQuestion.status == "approved")
        .options(selectinload(AptitudeQuestion.options))
    )
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Daily challenge question unavailable.")
    apt_sess = AptitudeSession(
        student_id=student_id,
        mode="daily_challenge",
        title="Daily Aptitude Challenge",
        status="in_progress",
        is_timed=True,
        duration_seconds=max(120, q.estimated_seconds * 2),
        expires_at=datetime.now(UTC) + timedelta(seconds=max(120, q.estimated_seconds * 2)),
        total_questions=1,
        max_score=1.0,
        positive_marks=1.0,
        negative_marks=0.0,
    )
    session.add(apt_sess)
    await session.flush()
    opt_keys = [o.option_key for o in q.options]
    session.add(
        AptitudeSessionQuestion(
            session_id=apt_sess.id,
            question_id=q.id,
            question_version=q.version,
            option_order=opt_keys,
            display_order=0,
        )
    )
    await session.commit()
    return await _serialize_session(session, apt_sess, include_review=False)


async def start_mock_test_session(
    session: AsyncSession,
    student_id: uuid.UUID,
    payload: StartMockTestRequest,
) -> AptitudeSessionOut:
    title = payload.title or "Custom Mock Test"
    mode = "mock_test"
    duration_minutes = payload.duration_minutes
    pos_marks = payload.positive_marks
    neg_marks = payload.negative_marks
    req_proctoring = payload.requires_proctoring
    is_verified = payload.is_verified_assessment
    section_specs: list[tuple[str, uuid.UUID | None, uuid.UUID | None, int, int, int]] = []

    if payload.company_pattern_id:
        pat = await session.get(AptitudeCompanyPattern, payload.company_pattern_id)
        if pat is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Company pattern not found.")
        if not pat.is_verified or not pat.is_enabled:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "This company-style pattern is not verified/enabled yet. Only verified company patterns may be launched.",
            )
        title = f"{pat.company_name} — Company-Style Mock Test"
        mode = "company_style"
        duration_minutes = pat.duration_minutes
        pos_marks = pat.positive_marks
        neg_marks = pat.negative_marks
        for sec in pat.section_distribution or []:
            cat_id = uuid.UUID(sec["category_id"]) if sec.get("category_id") else None
            section_specs.append(
                (str(sec.get("name") or "General"), cat_id, None, 1, 5, int(sec.get("question_count") or 5))
            )
    elif payload.test_config_id:
        cfg = await session.scalar(
            select(AptitudeTestConfig)
            .where(AptitudeTestConfig.id == payload.test_config_id, AptitudeTestConfig.is_active.is_(True))
            .options(selectinload(AptitudeTestConfig.sections))
        )
        if cfg is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Mock test configuration not found.")
        title = cfg.title
        mode = "verified_assessment" if cfg.is_verified_assessment else "mock_test"
        duration_minutes = cfg.duration_minutes
        pos_marks = cfg.positive_marks
        neg_marks = cfg.negative_marks
        req_proctoring = cfg.requires_proctoring
        is_verified = cfg.is_verified_assessment
        for s in cfg.sections:
            section_specs.append(
                (s.name, s.category_id, s.topic_id, s.difficulty_min, s.difficulty_max, s.question_count)
            )
    else:
        if is_verified:
            mode = "verified_assessment"
            req_proctoring = True
        if payload.category_ids:
            per_cat = max(1, payload.question_count // len(payload.category_ids))
            cats = {c.id: c.name for c in (await session.scalars(select(AptitudeCategory))).all()}
            for cid in payload.category_ids:
                section_specs.append(
                    (cats.get(cid, "Section"), cid, None, payload.difficulty_min, payload.difficulty_max, per_cat)
                )
        elif payload.topic_ids:
            per_t = max(1, payload.question_count // len(payload.topic_ids))
            tops = {t.id: t.name for t in (await session.scalars(select(AptitudeTopic))).all()}
            for tid in payload.topic_ids:
                section_specs.append(
                    (tops.get(tid, "Topic"), None, tid, payload.difficulty_min, payload.difficulty_max, per_t)
                )
        else:
            section_specs.append(
                ("General Aptitude", None, None, payload.difficulty_min, payload.difficulty_max, payload.question_count)
            )

    rng = random.Random()
    picked_ids: set[uuid.UUID] = set()
    assigned: list[tuple[AptitudeQuestion, str]] = []
    for sec_name, cat_id, topic_id, d_min, d_max, count in section_specs:
        stmt = (
            select(AptitudeQuestion)
            .where(
                AptitudeQuestion.status == "approved",
                AptitudeQuestion.difficulty >= d_min,
                AptitudeQuestion.difficulty <= d_max,
            )
            .options(selectinload(AptitudeQuestion.options))
        )
        if is_verified:
            stmt = stmt.where(AptitudeQuestion.verified_for_proctored.is_(True))
        if cat_id:
            stmt = stmt.where(AptitudeQuestion.category_id == cat_id)
        if topic_id:
            stmt = stmt.where(AptitudeQuestion.topic_id == topic_id)
        pool = [q for q in (await session.scalars(stmt.limit(400))).all() if q.id not in picked_ids]
        # For full-range mock tests (1..5), sample toward competitive placement distribution:
        # 5% Beginner, 10% Easy, 35% Medium, 35% Hard, 15% Expert.
        if d_min <= 1 and d_max >= 5 and len(pool) >= count >= 5:
            by_d: dict[int, list[AptitudeQuestion]] = {d: [] for d in range(1, 6)}
            for q in pool:
                by_d[q.difficulty].append(q)
            for d_list in by_d.values():
                rng.shuffle(d_list)
            weights = {1: 0.05, 2: 0.10, 3: 0.35, 4: 0.35, 5: 0.15}
            chosen: list[AptitudeQuestion] = []
            used_local: set[uuid.UUID] = set()
            for d_lvl in (3, 4, 5, 2, 1):
                quota = round(count * weights[d_lvl])
                for q in by_d[d_lvl][:quota]:
                    if len(chosen) < count and q.id not in used_local:
                        chosen.append(q)
                        used_local.add(q.id)
            remaining = [q for q in pool if q.id not in used_local]
            rng.shuffle(remaining)
            for q in remaining:
                if len(chosen) >= count:
                    break
                chosen.append(q)
            rng.shuffle(chosen)
            for q in chosen:
                picked_ids.add(q.id)
                assigned.append((q, sec_name))
        else:
            rng.shuffle(pool)
            for q in pool[:count]:
                picked_ids.add(q.id)
                assigned.append((q, sec_name))

    if not assigned:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Insufficient approved questions available to assemble this mock test.",
        )

    now = datetime.now(UTC)
    duration_s = duration_minutes * 60
    apt_sess = AptitudeSession(
        student_id=student_id,
        test_config_id=payload.test_config_id,
        mode=mode,
        title=title,
        status="in_progress",
        is_timed=True,
        duration_seconds=duration_s,
        expires_at=now + timedelta(seconds=duration_s),
        positive_marks=pos_marks,
        negative_marks=neg_marks,
        requires_proctoring=req_proctoring,
        is_verified_assessment=is_verified,
        proctoring_session_id=payload.proctoring_session_id,
        total_questions=len(assigned),
        max_score=round(len(assigned) * pos_marks, 2),
        verification_status="pending_review" if is_verified else "unverified",
        integrity_review_status="pending_manual_review" if req_proctoring else "not_required",
    )
    session.add(apt_sess)
    await session.flush()

    for idx, (q, sec_name) in enumerate(assigned):
        opt_keys = [o.option_key for o in q.options]
        rng.shuffle(opt_keys)
        session.add(
            AptitudeSessionQuestion(
                session_id=apt_sess.id,
                question_id=q.id,
                question_version=q.version,
                section_name=sec_name,
                option_order=opt_keys,
                display_order=idx,
            )
        )
    await session.commit()
    return await _serialize_session(session, apt_sess, include_review=False)


async def save_or_grade_answer(
    session: AsyncSession,
    student_id: uuid.UUID,
    session_id: uuid.UUID,
    payload: SubmitAnswerRequest,
) -> AnswerFeedbackOut:
    apt_sess = await session.get(AptitudeSession, session_id)
    if apt_sess is None or apt_sess.student_id != student_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aptitude session not found.")
    if apt_sess.status != "in_progress":
        raise HTTPException(status.HTTP_409_CONFLICT, "Session is already submitted or closed.")
    if apt_sess.is_timed and apt_sess.expires_at is not None:
        exp = apt_sess.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=UTC)
        if datetime.now(UTC) > exp:
            await finalize_session(session, student_id, session_id, timed_out=True)
            raise HTTPException(status.HTTP_409_CONFLICT, "Session timer expired and was auto-submitted.")

    sq = await session.scalar(
        select(AptitudeSessionQuestion).where(
            and_(
                AptitudeSessionQuestion.session_id == session_id,
                AptitudeSessionQuestion.question_id == payload.question_id,
            )
        )
    )
    if sq is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question does not belong to this session.")

    q = await session.scalar(
        select(AptitudeQuestion)
        .where(AptitudeQuestion.id == payload.question_id)
        .options(selectinload(AptitudeQuestion.options))
    )
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")

    resp = await session.scalar(
        select(AptitudeResponse).where(
            AptitudeResponse.session_id == session_id,
            AptitudeResponse.question_id == payload.question_id,
        )
    )
    if resp is None:
        resp = AptitudeResponse(
            session_id=session_id,
            student_id=student_id,
            question_id=payload.question_id,
        )
        session.add(resp)

    resp.answer_payload = payload.answer_payload
    resp.response_time_ms = payload.response_time_ms
    resp.marked_for_review = payload.marked_for_review
    resp.skipped = payload.skipped
    resp.answered_at = datetime.now(UTC)

    # Scored/mock/proctored tests NEVER reveal answers/explanations before submission!
    if apt_sess.mode in SCORED_MODES:
        await session.commit()
        return AnswerFeedbackOut(question_id=q.id, saved=True)

    # Immediate feedback for practice, adaptive practice, daily challenge, revision
    if payload.skipped or not payload.answer_payload:
        resp.is_correct = None
        resp.marks_awarded = 0.0
        await schedule_revision_item(
            session,
            student_id=student_id,
            question_id=q.id,
            reason="skipped",
            recalled_correctly=False,
            response_time_ms=payload.response_time_ms,
            estimated_seconds=q.estimated_seconds,
        )
        await session.commit()
        return AnswerFeedbackOut(question_id=q.id, saved=True)

    is_correct = evaluate_answer(q, payload.answer_payload)
    resp.is_correct = is_correct
    resp.marks_awarded = apt_sess.positive_marks if is_correct else -apt_sess.negative_marks

    prof = await update_topic_proficiency(
        session,
        student_id=student_id,
        topic_id=q.topic_id,
        is_correct=is_correct,
        response_time_ms=payload.response_time_ms,
        question_difficulty=q.difficulty,
        estimated_seconds=q.estimated_seconds,
    )
    m_type, m_conf, m_note = analyze_mistake(
        is_correct=is_correct,
        skipped=False,
        response_time_ms=payload.response_time_ms,
        estimated_seconds=q.estimated_seconds,
        question_type=q.question_type,
        topic_proficiency=prof.proficiency_score,
    )
    resp.mistake_type = m_type
    resp.mistake_confidence = m_conf
    resp.mistake_note = m_note

    q.usage_count += 1
    if is_correct:
        q.correct_count += 1
    q.total_response_ms += payload.response_time_ms

    await schedule_revision_item(
        session,
        student_id=student_id,
        question_id=q.id,
        reason="incorrect" if not is_correct else "practice",
        recalled_correctly=is_correct,
        response_time_ms=payload.response_time_ms,
        estimated_seconds=q.estimated_seconds,
    )
    await touch_learning_streak(session, student_id)
    await session.commit()

    return AnswerFeedbackOut(
        question_id=q.id,
        saved=True,
        is_correct=is_correct,
        marks_awarded=resp.marks_awarded,
        correct_answer=q.correct_answer,
        explanation=q.explanation,
        alternative_methods=list(q.alternative_methods or []),
        shortcut_methods=list(q.shortcut_methods or []),
        mistake_type=m_type,
        mistake_confidence=m_conf,
        mistake_note=m_note,
        updated_proficiency=prof.proficiency_score,
        next_recommended_difficulty=prof.current_difficulty,
    )


async def finalize_session(
    session: AsyncSession,
    student_id: uuid.UUID,
    session_id: uuid.UUID,
    *,
    idempotency_key: str | None = None,
    proctoring_session_id: uuid.UUID | None = None,
    timed_out: bool = False,
) -> AptitudeSessionOut:
    apt_sess = await session.get(AptitudeSession, session_id)
    if apt_sess is None or apt_sess.student_id != student_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aptitude session not found.")

    # Idempotent return if already submitted
    if apt_sess.status in ("submitted", "timed_out"):
        return await _serialize_session(session, apt_sess, include_review=True)

    if idempotency_key:
        existing_key = await session.scalar(
            select(AptitudeSession.id).where(AptitudeSession.submission_idempotency_key == idempotency_key)
        )
        if existing_key is not None and existing_key != apt_sess.id:
            raise HTTPException(status.HTTP_409_CONFLICT, "Idempotency key already used.")
        apt_sess.submission_idempotency_key = idempotency_key

    if proctoring_session_id is not None:
        proc = await session.get(ProctoringSession, proctoring_session_id)
        if proc is not None and proc.student_id == student_id:
            apt_sess.proctoring_session_id = proc.id

    sq_rows = list(
        (
            await session.scalars(
                select(AptitudeSessionQuestion).where(AptitudeSessionQuestion.session_id == apt_sess.id)
            )
        ).all()
    )
    q_ids = [sq.question_id for sq in sq_rows]
    q_map = {
        q.id: q
        for q in (
            await session.scalars(
                select(AptitudeQuestion)
                .where(AptitudeQuestion.id.in_(q_ids))
                .options(selectinload(AptitudeQuestion.options))
            )
        ).all()
    }
    resp_map = {
        r.question_id: r
        for r in (
            await session.scalars(
                select(AptitudeResponse).where(AptitudeResponse.session_id == apt_sess.id)
            )
        ).all()
    }
    cats = {c.id: c.name for c in (await session.scalars(select(AptitudeCategory))).all()}

    correct = incorrect = skipped = total_ms = 0
    raw_score = 0.0
    cat_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {"correct": 0, "total": 0})

    for q_id, q in q_map.items():
        c_name = cats.get(q.category_id, "General")
        cat_stats[c_name]["total"] += 1
        r = resp_map.get(q_id)
        if r is None or r.skipped or not r.answer_payload:
            skipped += 1
            if r is not None:
                r.skipped = True
                r.is_correct = None
                r.marks_awarded = 0.0
            continue

        total_ms += max(0, r.response_time_ms)
        is_correct = evaluate_answer(q, r.answer_payload)
        r.is_correct = is_correct
        if is_correct:
            correct += 1
            cat_stats[c_name]["correct"] += 1
            r.marks_awarded = apt_sess.positive_marks
            raw_score += apt_sess.positive_marks
        else:
            incorrect += 1
            r.marks_awarded = -apt_sess.negative_marks
            raw_score -= apt_sess.negative_marks

        # Update topic proficiency & revision for scored test submissions
        if apt_sess.mode in SCORED_MODES:
            prof = await update_topic_proficiency(
                session,
                student_id=student_id,
                topic_id=q.topic_id,
                is_correct=is_correct,
                response_time_ms=r.response_time_ms,
                question_difficulty=q.difficulty,
                estimated_seconds=q.estimated_seconds,
            )
            m_type, m_conf, m_note = analyze_mistake(
                is_correct=is_correct,
                skipped=False,
                response_time_ms=r.response_time_ms,
                estimated_seconds=q.estimated_seconds,
                question_type=q.question_type,
                topic_proficiency=prof.proficiency_score,
            )
            r.mistake_type = m_type
            r.mistake_confidence = m_conf
            r.mistake_note = m_note
            q.usage_count += 1
            if is_correct:
                q.correct_count += 1
            q.total_response_ms += r.response_time_ms
            if not is_correct:
                await schedule_revision_item(
                    session,
                    student_id=student_id,
                    question_id=q.id,
                    reason="incorrect",
                    recalled_correctly=False,
                    response_time_ms=r.response_time_ms,
                    estimated_seconds=q.estimated_seconds,
                )

    max_score = float(len(q_map) * apt_sess.positive_marks)
    pct = round(max(0.0, (raw_score / max(max_score, 1.0)) * 100.0), 1)

    apt_sess.status = "timed_out" if timed_out else "submitted"
    apt_sess.submitted_at = datetime.now(UTC)
    apt_sess.correct_count = correct
    apt_sess.incorrect_count = incorrect
    apt_sess.skipped_count = skipped
    apt_sess.raw_score = round(raw_score, 2)
    apt_sess.max_score = round(max_score, 2)
    apt_sess.percentage = pct
    apt_sess.total_time_ms = total_ms
    apt_sess.category_breakdown = {
        name: {
            "correct": d["correct"],
            "total": d["total"],
            "percentage": round((d["correct"] / d["total"]) * 100.0, 1) if d["total"] else 0.0,
        }
        for name, d in cat_stats.items()
    }

    # Verified Aptitude Score & Evidence Graph Integration
    if apt_sess.is_verified_assessment:
        integrity_status = "pending_manual_review"
        ver_status = "pending_review"
        all_questions_approved = bool(q_map) and all(
            q.status == "approved" and q.verified_for_proctored for q in q_map.values()
        )
        student_rec = await session.get(Student, student_id)
        if apt_sess.proctoring_session_id and all_questions_approved and student_rec is not None:
            proc = await session.get(ProctoringSession, apt_sess.proctoring_session_id)
            if (
                proc is not None
                and proc.student_id == student_id
                and proc.status == ProctoringSessionStatus.completed
            ):
                # Low risk + completed proctoring + approved proctored question set clears automatically;
                # elevated risk or incomplete proctoring always routes to fair manual review.
                if proc.risk_level == ProctoringRiskLevel.low:
                    integrity_status = "clear"
                    ver_status = "verified"
                else:
                    integrity_status = "pending_manual_review"
                    ver_status = "flagged"
        apt_sess.integrity_review_status = integrity_status
        apt_sess.verification_status = ver_status

        if ver_status == "verified" and apt_sess.evidence_id is None:
            ev = Evidence(
                student_id=student_id,
                evidence_type=EvidenceType.certification,
                title=f"Verified Aptitude Score: {apt_sess.title}",
                description=(
                    f"Completed verified proctored aptitude assessment with score {pct}% "
                    f"({apt_sess.raw_score}/{apt_sess.max_score})."
                ),
                raw_metadata={
                    "provenance": "lumina_aptitude_verified",
                    "aptitude_session_id": str(apt_sess.id),
                    "proctoring_session_id": str(apt_sess.proctoring_session_id) if apt_sess.proctoring_session_id else None,
                    "raw_score": apt_sess.raw_score,
                    "max_score": apt_sess.max_score,
                    "percentage": pct,
                    "duration_ms": total_ms,
                    "category_breakdown": apt_sess.category_breakdown,
                    "integrity_review_status": integrity_status,
                    "all_questions_approved": all_questions_approved,
                    "verified_at": datetime.now(UTC).isoformat(),
                },
                extraction_status=ExtractionStatus.extracted,
            )
            session.add(ev)
            await session.flush()
            apt_sess.evidence_id = ev.id

        await create_social_notification(
            session,
            recipient_id=student_id,
            actor_id=None,
            notification_type="collaboration_decision",
            title="Verified Aptitude Assessment Completed",
            body=f"{apt_sess.title}: {pct}% ({ver_status.replace('_', ' ')}).",
            entity_type="aptitude_session",
            entity_id=apt_sess.id,
            action_url="/upskill/aptitude",
            dedupe_key=f"apt-verified:{apt_sess.id}",
        )

        session.add(
            AuditLog(
                actor_id=student_id,
                action="aptitude_verified_assessment_submitted",
                entity_type="aptitude_session",
                entity_id=apt_sess.id,
                details={
                    "actor_role": "student",
                    "percentage": pct,
                    "verification_status": ver_status,
                    "integrity_review_status": integrity_status,
                    "all_questions_approved": all_questions_approved,
                    "evidence_id": str(apt_sess.evidence_id) if apt_sess.evidence_id else None,
                },
            )
        )

    await touch_learning_streak(session, student_id)
    await session.commit()
    return await _serialize_session(session, apt_sess, include_review=True)


async def get_student_session(
    session: AsyncSession, student_id: uuid.UUID, session_id: uuid.UUID
) -> AptitudeSessionOut:
    apt_sess = await session.get(AptitudeSession, session_id)
    if apt_sess is None or apt_sess.student_id != student_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aptitude session not found.")
    return await _serialize_session(session, apt_sess, include_review=apt_sess.status in ("submitted", "timed_out"))


async def list_recruiter_verified_aptitude(
    session: AsyncSession, student_id: uuid.UUID
) -> dict[str, Any]:
    """Authorized recruiter view: ONLY verified aptitude evidence when student consented."""
    student = await session.get(Student, student_id)
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidate not found.")
    if not getattr(student, "recruiter_evidence_consent", False):
        return {
            "student_id": str(student_id),
            "consent_granted": False,
            "verified_assessments": [],
        }

    verified_sessions = list(
        (
            await session.scalars(
                select(AptitudeSession)
                .where(
                    AptitudeSession.student_id == student_id,
                    AptitudeSession.is_verified_assessment.is_(True),
                    AptitudeSession.verification_status == "verified",
                    AptitudeSession.status.in_(["submitted", "timed_out"]),
                )
                .order_by(AptitudeSession.submitted_at.desc())
            )
        ).all()
    )
    return {
        "student_id": str(student_id),
        "consent_granted": True,
        "verified_assessments": [
            {
                "assessment_id": str(s.id),
                "title": s.title,
                "date": s.submitted_at.isoformat() if s.submitted_at else None,
                "raw_score": s.raw_score,
                "max_score": s.max_score,
                "percentage": s.percentage,
                "duration_seconds": round(s.total_time_ms / 1000.0, 1),
                "category_breakdown": s.category_breakdown,
                "verification_status": s.verification_status,
                "evidence_id": str(s.evidence_id) if s.evidence_id else None,
                "provenance": "lumina_aptitude_verified",
            }
            for s in verified_sessions
        ],
    }
