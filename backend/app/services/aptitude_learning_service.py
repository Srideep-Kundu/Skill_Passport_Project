"""Intelligent Learning Services: Adaptive Engine, Mistake Analysis, SM-2 Revision,
Streaks, Daily Challenge, Personalized Roadmap, Placement Readiness Index & Analytics.

Zero fabricated metrics: empty or insufficient cohorts return explicit empty/null markers.
"""

from __future__ import annotations

import statistics
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.aptitude import (
    AptitudeArenaMatch,
    AptitudeBookmark,
    AptitudeCategory,
    AptitudeDailyChallenge,
    AptitudeLearningStreak,
    AptitudeQuestion,
    AptitudeRating,
    AptitudeRatingHistory,
    AptitudeResponse,
    AptitudeRevisionItem,
    AptitudeRoadmap,
    AptitudeSession,
    AptitudeTestConfig,
    AptitudeTopic,
    AptitudeTopicProficiency,
)
from app.models.domain import Student


def analyze_mistake(
    *,
    is_correct: bool,
    skipped: bool,
    response_time_ms: int,
    estimated_seconds: int,
    question_type: str,
    topic_proficiency: float,
) -> tuple[str | None, str | None, str | None]:
    """Deterministic mistake classification with explicit uncertainty labels."""
    if is_correct or skipped:
        return None, None, None
    est_ms = max(10_000, estimated_seconds * 1000)
    if response_time_ms > 0 and response_time_ms < est_ms * 0.25:
        return (
            "rushed_guess",
            "medium",
            "Response was submitted much faster than the estimated solving time. Pause to verify constraints before locking in your answer.",
        )
    if response_time_ms > est_ms * 1.6:
        return (
            "time_pressure",
            "medium",
            "Solving took significantly longer than target pace. Practice shortcut methods or break down the setup earlier.",
        )
    if topic_proficiency < 45.0:
        return (
            "conceptual_gap",
            "low",
            "Repeated difficulty in this topic suggests reviewing core concepts and solved examples before increasing difficulty.",
        )
    if question_type == "numerical":
        return (
            "calculation_error",
            "low",
            "Check intermediate arithmetic, units, and sign conventions; an exact numerical mismatch occurred.",
        )
    return (
        "question_interpretation",
        "low",
        "Possible misread of conditions or formula selection. Compare your steps against the verified explanation below.",
    )


async def update_topic_proficiency(
    session: AsyncSession,
    *,
    student_id: uuid.UUID,
    topic_id: uuid.UUID,
    is_correct: bool,
    response_time_ms: int,
    question_difficulty: int,
    estimated_seconds: int,
) -> AptitudeTopicProficiency:
    """Rule-based adaptive proficiency update & smoothed difficulty recommendation."""
    prof = await session.scalar(
        select(AptitudeTopicProficiency).where(
            AptitudeTopicProficiency.student_id == student_id,
            AptitudeTopicProficiency.topic_id == topic_id,
        )
    )
    if prof is None:
        prof = AptitudeTopicProficiency(
            student_id=student_id,
            topic_id=topic_id,
            proficiency_score=50.0,
            attempts=0,
            correct_attempts=0,
            total_response_ms=0,
            current_difficulty=3,
            recent_outcomes=[],
        )
        session.add(prof)
        await session.flush()

    prof.attempts += 1
    if is_correct:
        prof.correct_attempts += 1
    prof.total_response_ms += max(0, response_time_ms)
    prof.last_practiced_at = datetime.now(UTC)

    # Track rolling window of last 10 responses for smoothed adaptive difficulty
    recent = list(prof.recent_outcomes or [])
    recent.append({"ok": is_correct, "diff": question_difficulty, "ms": response_time_ms})
    prof.recent_outcomes = recent[-10:]

    # Speed bonus bounded cleanly so accuracy dominates proficiency
    est_ms = max(10_000, estimated_seconds * 1000)
    speed_factor = 1.05 if (is_correct and 0 < response_time_ms <= est_ms) else 1.0
    diff_weight = 0.8 + (question_difficulty * 0.12)
    delta = (6.0 * diff_weight * speed_factor) if is_correct else (-4.5 * (1.4 - question_difficulty * 0.08))
    prof.proficiency_score = round(max(0.0, min(100.0, prof.proficiency_score + delta)), 2)

    # Smooth adaptive difficulty transition (max +-1 per window check, requires >= 3 recent attempts)
    window = prof.recent_outcomes[-4:]
    if len(window) >= 3:
        acc = sum(1 for item in window if item.get("ok")) / len(window)
        if acc >= 0.75 and prof.current_difficulty < 5:
            prof.current_difficulty += 1
        elif acc <= 0.34 and prof.current_difficulty > 1:
            prof.current_difficulty -= 1

    await session.flush()
    return prof


async def touch_learning_streak(session: AsyncSession, student_id: uuid.UUID) -> AptitudeLearningStreak:
    today = datetime.now(UTC).date()
    streak = await session.get(AptitudeLearningStreak, student_id)
    if streak is None:
        streak = AptitudeLearningStreak(
            student_id=student_id,
            current_streak=1,
            longest_streak=1,
            last_active_date=today,
        )
        session.add(streak)
        await session.flush()
        return streak

    if streak.last_active_date == today:
        return streak
    if streak.last_active_date == today - timedelta(days=1):
        streak.current_streak += 1
    else:
        streak.current_streak = 1
    streak.longest_streak = max(streak.longest_streak, streak.current_streak)
    streak.last_active_date = today
    await session.flush()
    return streak


async def schedule_revision_item(
    session: AsyncSession,
    *,
    student_id: uuid.UUID,
    question_id: uuid.UUID,
    reason: str,
    recalled_correctly: bool,
    response_time_ms: int = 0,
    estimated_seconds: int = 60,
) -> AptitudeRevisionItem:
    """SM-2 inspired spaced repetition scheduler."""
    item = await session.scalar(
        select(AptitudeRevisionItem).where(
            AptitudeRevisionItem.student_id == student_id,
            AptitudeRevisionItem.question_id == question_id,
        )
    )
    now = datetime.now(UTC)
    if item is None:
        item = AptitudeRevisionItem(
            student_id=student_id,
            question_id=question_id,
            reason=reason,
            ease_factor=2.5,
            interval_days=1,
            repetitions=0,
            priority_score=1.0 if reason == "incorrect" else 0.7,
            understood=False,
            next_review_at=now + timedelta(days=1),
        )
        session.add(item)
        await session.flush()

    if recalled_correctly:
        quality = 5 if (0 < response_time_ms <= estimated_seconds * 1000) else 4
        if item.repetitions == 0:
            item.interval_days = 1
        elif item.repetitions == 1:
            item.interval_days = 3
        else:
            item.interval_days = max(1, round(item.interval_days * item.ease_factor))
        item.repetitions += 1
        item.ease_factor = max(1.3, round(item.ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)), 2))
        item.priority_score = round(max(0.1, item.priority_score * 0.65), 2)
    else:
        item.repetitions = 0
        item.interval_days = 1
        item.ease_factor = max(1.3, round(item.ease_factor - 0.2, 2))
        item.priority_score = round(min(5.0, item.priority_score + 0.8), 2)
        item.understood = False
        item.reason = reason

    item.last_reviewed_at = now
    item.next_review_at = now + timedelta(days=item.interval_days)
    await session.flush()
    return item


async def get_or_create_daily_challenge(session: AsyncSession) -> dict[str, Any] | None:
    today = datetime.now(UTC).date()
    daily = await session.scalar(
        select(AptitudeDailyChallenge).where(AptitudeDailyChallenge.challenge_date == today)
    )
    if daily is None:
        q = await session.scalar(
            select(AptitudeQuestion)
            .where(AptitudeQuestion.status == "approved")
            .order_by(AptitudeQuestion.usage_count.asc(), AptitudeQuestion.created_at.asc())
            .limit(1)
        )
        if q is None:
            return None
        daily = AptitudeDailyChallenge(challenge_date=today, question_id=q.id, bonus_xp=25)
        session.add(daily)
        await session.flush()
    q = await session.get(AptitudeQuestion, daily.question_id)
    if q is None:
        return None
    topic = await session.get(AptitudeTopic, q.topic_id)
    cat = await session.get(AptitudeCategory, q.category_id)
    return {
        "challenge_date": daily.challenge_date.isoformat(),
        "question_id": str(q.id),
        "category_name": cat.name if cat else "",
        "topic_name": topic.name if topic else "",
        "difficulty": q.difficulty,
        "bonus_xp": daily.bonus_xp,
    }


async def compute_placement_readiness(
    session: AsyncSession, student_id: uuid.UUID
) -> dict[str, Any]:
    """Transparent Placement Readiness Index (preparation indicator, never a placement guarantee)."""
    profs = list(
        (
            await session.scalars(
                select(AptitudeTopicProficiency).where(
                    AptitudeTopicProficiency.student_id == student_id
                )
            )
        ).all()
    )
    completed_mocks = list(
        (
            await session.scalars(
                select(AptitudeSession).where(
                    AptitudeSession.student_id == student_id,
                    AptitudeSession.mode.in_(["mock_test", "company_style", "verified_assessment"]),
                    AptitudeSession.status.in_(["submitted", "timed_out"]),
                )
            )
        ).all()
    )
    total_attempts = sum(p.attempts for p in profs)
    if total_attempts < 5 and not completed_mocks:
        return {
            "score": None,
            "status": "insufficient_data",
            "disclaimer": "Complete at least 5 practice questions or 1 mock test to calculate your Placement Readiness Index. This is a preparation indicator, not a placement probability.",
            "factors": {},
        }

    total_correct = sum(p.correct_attempts for p in profs)
    accuracy = (total_correct / total_attempts) * 100.0 if total_attempts else 0.0
    avg_prof = sum(p.proficiency_score for p in profs) / len(profs) if profs else 0.0
    mock_avg = (
        sum(m.percentage for m in completed_mocks) / len(completed_mocks)
        if completed_mocks
        else avg_prof
    )
    streak = await session.get(AptitudeLearningStreak, student_id)
    consistency = min(100.0, ((streak.current_streak if streak else 0) / 14.0) * 100.0)
    coverage = min(100.0, (len(profs) / 15.0) * 100.0)

    readiness = round(
        0.35 * avg_prof + 0.25 * mock_avg + 0.20 * accuracy + 0.10 * coverage + 0.10 * consistency,
        1,
    )
    return {
        "score": readiness,
        "status": "computed" if total_attempts >= 15 else "preliminary",
        "disclaimer": "Preparation indicator computed deterministically from your recorded practice and mock-test data — not a guaranteed placement probability.",
        "factors": {
            "topic_proficiency": {"value": round(avg_prof, 1), "weight": 0.35},
            "mock_test_performance": {"value": round(mock_avg, 1), "weight": 0.25},
            "accuracy": {"value": round(accuracy, 1), "weight": 0.20},
            "topic_coverage": {"value": round(coverage, 1), "weight": 0.10},
            "consistency": {"value": round(consistency, 1), "weight": 0.10},
        },
    }


async def build_personalized_roadmap(
    session: AsyncSession, student_id: uuid.UUID
) -> dict[str, Any]:
    student = await session.get(Student, student_id)
    roadmap = await session.get(AptitudeRoadmap, student_id)
    career_goals = student.career_goals if (student and isinstance(student.career_goals, dict)) else {}

    target_companies = (roadmap.target_companies if roadmap else None) or []
    target_roles = (roadmap.target_roles if roadmap else None) or list(career_goals.get("target_roles") or [])
    daily_minutes = roadmap.daily_study_minutes if roadmap else 45
    placement_date = roadmap.placement_date if roadmap else None

    profs = {
        p.topic_id: p
        for p in (
            await session.scalars(
                select(AptitudeTopicProficiency).where(AptitudeTopicProficiency.student_id == student_id)
            )
        ).all()
    }
    topics = (await session.scalars(select(AptitudeTopic).order_by(AptitudeTopic.display_order))).all()
    cats = {c.id: c.name for c in (await session.scalars(select(AptitudeCategory))).all()}

    weak_topics = sorted(
        [
            {
                "topic_id": str(t.id),
                "topic_name": t.name,
                "category_name": cats.get(t.category_id, ""),
                "proficiency": round(profs[t.id].proficiency_score, 1) if t.id in profs else None,
                "attempts": profs[t.id].attempts if t.id in profs else 0,
                "recommended_daily_questions": max(4, daily_minutes // 10),
            }
            for t in topics
        ],
        key=lambda x: (x["proficiency"] if x["proficiency"] is not None else -1.0, x["attempts"]),
    )[:8]

    milestones = [
        {"week": 1, "goal": "Build foundation across top 3 weakest topics", "daily_target": max(5, daily_minutes // 8)},
        {"week": 2, "goal": "Complete 2 sectional mock tests and clear revision queue", "daily_target": max(8, daily_minutes // 6)},
        {"week": 3, "goal": "Attempt 1 full-length mock test & review mistake patterns", "daily_target": max(10, daily_minutes // 5)},
    ]
    return {
        "target_companies": target_companies,
        "target_roles": target_roles,
        "placement_date": placement_date.isoformat() if placement_date else None,
        "daily_study_minutes": daily_minutes,
        "recommended_topics": weak_topics,
        "milestones": milestones,
    }


async def build_dashboard_summary(session: AsyncSession, student_id: uuid.UUID) -> dict[str, Any]:
    responses = list(
        (
            await session.scalars(
                select(AptitudeResponse).where(AptitudeResponse.student_id == student_id)
            )
        ).all()
    )
    sessions = list(
        (
            await session.scalars(
                select(AptitudeSession)
                .where(AptitudeSession.student_id == student_id)
                .order_by(AptitudeSession.started_at.desc())
                .limit(20)
            )
        ).all()
    )
    profs = list(
        (
            await session.scalars(
                select(AptitudeTopicProficiency).where(AptitudeTopicProficiency.student_id == student_id)
            )
        ).all()
    )
    topics = {t.id: t for t in (await session.scalars(select(AptitudeTopic))).all()}
    cats = {c.id: c for c in (await session.scalars(select(AptitudeCategory))).all()}
    streak = await session.get(AptitudeLearningStreak, student_id)
    readiness = await compute_placement_readiness(session, student_id)
    daily = await get_or_create_daily_challenge(session)
    roadmap = await build_personalized_roadmap(session, student_id)

    due_revision = int(
        (
            await session.scalar(
                select(func.count(AptitudeRevisionItem.id)).where(
                    AptitudeRevisionItem.student_id == student_id,
                    AptitudeRevisionItem.understood.is_(False),
                    AptitudeRevisionItem.next_review_at <= datetime.now(UTC) + timedelta(days=1),
                )
            )
        )
        or 0
    )
    bookmarks_count = int(
        (
            await session.scalar(
                select(func.count(AptitudeBookmark.id)).where(AptitudeBookmark.student_id == student_id)
            )
        )
        or 0
    )
    scheduled_tests = [
        {
            "id": str(tc.id),
            "title": tc.title,
            "test_type": tc.test_type,
            "duration_minutes": tc.duration_minutes,
            "total_questions": tc.total_questions,
            "scheduled_at": tc.scheduled_at.isoformat() if tc.scheduled_at else None,
        }
        for tc in (
            await session.scalars(
                select(AptitudeTestConfig)
                .where(AptitudeTestConfig.is_active.is_(True))
                .order_by(AptitudeTestConfig.created_at.desc())
                .limit(5)
            )
        ).all()
    ]

    attempted = [r for r in responses if not r.skipped and r.is_correct is not None]
    correct = sum(1 for r in attempted if r.is_correct)
    accuracy = round((correct / len(attempted)) * 100.0, 1) if attempted else None
    avg_time_s = (
        round((sum(r.response_time_ms for r in attempted) / len(attempted)) / 1000.0, 1)
        if attempted
        else None
    )
    tests_completed = sum(
        1
        for s in sessions
        if s.mode in ("mock_test", "company_style", "verified_assessment")
        and s.status in ("submitted", "timed_out")
    )
    overall_prof = (
        round(sum(p.proficiency_score for p in profs) / len(profs), 1) if profs else None
    )
    topic_items = [
        {
            "topic_id": str(p.topic_id),
            "topic_name": topics[p.topic_id].name if p.topic_id in topics else "",
            "category_name": (
                cats[topics[p.topic_id].category_id].name
                if p.topic_id in topics and topics[p.topic_id].category_id in cats
                else ""
            ),
            "proficiency": round(p.proficiency_score, 1),
            "attempts": p.attempts,
            "accuracy": round((p.correct_attempts / p.attempts) * 100.0, 1) if p.attempts else 0.0,
            "current_difficulty": p.current_difficulty,
        }
        for p in profs
    ]
    topic_items_sorted = sorted(
        topic_items,
        key=lambda x: float(x["proficiency"]) if isinstance(x["proficiency"], int | float) else 0.0,
        reverse=True,
    )
    verified_results = [
        {
            "session_id": str(s.id),
            "title": s.title,
            "percentage": s.percentage,
            "verification_status": s.verification_status,
            "integrity_review_status": s.integrity_review_status,
            "evidence_id": str(s.evidence_id) if s.evidence_id else None,
            "submitted_at": s.submitted_at.isoformat() if s.submitted_at else None,
        }
        for s in sessions
        if s.is_verified_assessment and s.status in ("submitted", "timed_out")
    ]

    return {
        "has_activity": bool(responses or sessions),
        "overall_proficiency": overall_prof,
        "placement_readiness": readiness,
        "overall_accuracy": accuracy,
        "avg_response_seconds": avg_time_s,
        "questions_attempted": len(attempted),
        "tests_completed": tests_completed,
        "current_streak": streak.current_streak if streak else 0,
        "longest_streak": streak.longest_streak if streak else 0,
        "daily_challenge": daily,
        "recent_sessions": [
            {
                "id": str(s.id),
                "mode": s.mode,
                "title": s.title,
                "status": s.status,
                "percentage": s.percentage,
                "raw_score": s.raw_score,
                "max_score": s.max_score,
                "verification_status": s.verification_status,
                "started_at": s.started_at.isoformat(),
            }
            for s in sessions[:8]
        ],
        "topic_proficiency": topic_items_sorted,
        "strongest_topics": topic_items_sorted[:3],
        "weakest_topics": list(reversed(topic_items_sorted[-3:])) if topic_items_sorted else [],
        "upcoming_tests": scheduled_tests,
        "roadmap": roadmap,
        "revision_summary": {"due_count": due_revision, "bookmarks_count": bookmarks_count},
        "verified_results": verified_results,
    }


async def build_analytics_report(
    session: AsyncSession,
    student_id: uuid.UUID,
    *,
    category_id: uuid.UUID | None = None,
    topic_id: uuid.UUID | None = None,
    difficulty: int | None = None,
    mode: str | None = None,
    days: int | None = None,
) -> dict[str, Any]:
    stmt = (
        select(AptitudeResponse, AptitudeQuestion, AptitudeSession)
        .join(AptitudeQuestion, AptitudeQuestion.id == AptitudeResponse.question_id)
        .join(AptitudeSession, AptitudeSession.id == AptitudeResponse.session_id)
        .where(AptitudeResponse.student_id == student_id)
    )
    if category_id:
        stmt = stmt.where(AptitudeQuestion.category_id == category_id)
    if topic_id:
        stmt = stmt.where(AptitudeQuestion.topic_id == topic_id)
    if difficulty:
        stmt = stmt.where(AptitudeQuestion.difficulty == difficulty)
    if mode:
        stmt = stmt.where(AptitudeSession.mode == mode)
    if days:
        cutoff = datetime.now(UTC) - timedelta(days=days)
        stmt = stmt.where(AptitudeResponse.answered_at >= cutoff)

    rows = (await session.execute(stmt.order_by(AptitudeResponse.answered_at.asc()))).all()
    cats = {c.id: c.name for c in (await session.scalars(select(AptitudeCategory))).all()}
    topics = {t.id: t.name for t in (await session.scalars(select(AptitudeTopic))).all()}

    correct = sum(1 for r, _q, _s in rows if r.is_correct is True and not r.skipped)
    incorrect = sum(1 for r, _q, _s in rows if r.is_correct is False and not r.skipped)
    skipped = sum(1 for r, _q, _s in rows if r.skipped)
    times = [r.response_time_ms / 1000.0 for r, _q, _s in rows if not r.skipped and r.response_time_ms > 0]

    by_cat: dict[str, dict[str, int]] = defaultdict(lambda: {"correct": 0, "total": 0})
    by_diff: dict[int, dict[str, Any]] = defaultdict(lambda: {"correct": 0, "total": 0, "time_sum": 0.0})
    by_topic: dict[str, dict[str, Any]] = defaultdict(lambda: {"correct": 0, "total": 0, "time_sum": 0.0})
    weekly: dict[str, dict[str, int]] = defaultdict(lambda: {"correct": 0, "total": 0})
    mistakes: dict[str, int] = defaultdict(int)
    scatter: list[dict[str, Any]] = []

    for r, q, _s in rows:
        if r.skipped:
            continue
        c_name = cats.get(q.category_id, "Unknown")
        t_name = topics.get(q.topic_id, "Unknown")
        by_cat[c_name]["total"] += 1
        by_diff[q.difficulty]["total"] += 1
        by_diff[q.difficulty]["time_sum"] += r.response_time_ms / 1000.0
        by_topic[t_name]["total"] += 1
        by_topic[t_name]["time_sum"] += r.response_time_ms / 1000.0
        wk = r.answered_at.strftime("%Y-%W") if r.answered_at else "unknown"
        weekly[wk]["total"] += 1
        if r.is_correct:
            by_cat[c_name]["correct"] += 1
            by_diff[q.difficulty]["correct"] += 1
            by_topic[t_name]["correct"] += 1
            weekly[wk]["correct"] += 1
        elif r.mistake_type:
            mistakes[r.mistake_type] += 1
        scatter.append(
            {
                "topic": t_name,
                "time_seconds": round(r.response_time_ms / 1000.0, 1),
                "correct": 1 if r.is_correct else 0,
                "difficulty": q.difficulty,
            }
        )

    # Real comparable cohort percentile (never fabricated!)
    percentile = None
    cohort_size = 0
    if correct + incorrect >= 5:
        my_acc = correct / (correct + incorrect)
        peer_rows = (
            await session.execute(
                select(
                    AptitudeResponse.student_id,
                    func.count(AptitudeResponse.id),
                    func.sum(cast(AptitudeResponse.is_correct, Integer)),
                )
                .where(AptitudeResponse.skipped.is_(False), AptitudeResponse.is_correct.is_not(None))
                .group_by(AptitudeResponse.student_id)
            )
        ).all()
        eligible_accs = [float(c or 0) / int(n) for _sid, n, c in peer_rows if int(n) >= 5]
        cohort_size = len(eligible_accs)
        if cohort_size >= 3:
            below_or_equal = sum(1 for a in eligible_accs if a <= my_acc)
            percentile = round((below_or_equal / cohort_size) * 100.0, 1)

    rating = await session.get(AptitudeRating, student_id)
    rating_history = list(
        (
            await session.scalars(
                select(AptitudeRatingHistory)
                .where(AptitudeRatingHistory.student_id == student_id)
                .order_by(AptitudeRatingHistory.created_at.asc())
                .limit(50)
            )
        ).all()
    )
    arena_matches_played = int(
        (
            await session.scalar(
                select(func.count(AptitudeArenaMatch.id)).where(
                    AptitudeArenaMatch.created_by_id == student_id,
                    AptitudeArenaMatch.status == "completed",
                )
            )
        )
        or 0
    )

    return {
        "has_sufficient_data": (correct + incorrect) >= 5,
        "correct_count": correct,
        "incorrect_count": incorrect,
        "skipped_count": skipped,
        "overall_accuracy": round((correct / (correct + incorrect)) * 100.0, 1) if (correct + incorrect) else None,
        "avg_solving_seconds": round(sum(times) / len(times), 1) if times else None,
        "median_solving_seconds": round(statistics.median(times), 1) if times else None,
        "percentile": percentile,
        "cohort_size": cohort_size,
        "category_breakdown": [
            {"name": k, "accuracy": round((v["correct"] / v["total"]) * 100.0, 1), "total": v["total"], "correct": v["correct"]}
            for k, v in by_cat.items()
        ],
        "difficulty_breakdown": [
            {
                "difficulty": d,
                "accuracy": round((v["correct"] / v["total"]) * 100.0, 1),
                "avg_seconds": round(v["time_sum"] / v["total"], 1),
                "total": v["total"],
            }
            for d, v in sorted(by_diff.items())
        ],
        "topic_heatmap": [
            {
                "topic": k,
                "accuracy": round((v["correct"] / v["total"]) * 100.0, 1),
                "avg_seconds": round(v["time_sum"] / v["total"], 1),
                "total": v["total"],
            }
            for k, v in sorted(by_topic.items())
        ],
        "weekly_trend": [
            {"week": k, "accuracy": round((v["correct"] / v["total"]) * 100.0, 1), "attempts": v["total"]}
            for k, v in sorted(weekly.items())
        ],
        "mistake_breakdown": [{"type": k, "count": v} for k, v in sorted(mistakes.items(), key=lambda x: -x[1])],
        "speed_vs_accuracy": scatter[-60:],
        "arena": {
            "rating": rating.rating if rating else 1200,
            "is_ranked": rating.is_ranked if rating else False,
            "wins": rating.wins if rating else 0,
            "losses": rating.losses if rating else 0,
            "draws": rating.draws if rating else 0,
            "matches_played": arena_matches_played,
            "rating_history": [
                {"rating": h.rating_after, "delta": h.delta, "created_at": h.created_at.isoformat()}
                for h in rating_history
            ],
        },
    }
