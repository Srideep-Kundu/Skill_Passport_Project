"""FastAPI REST & WebSocket Router for the Intelligent Aptitude Preparation & Assessment Platform."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import SessionLocal, get_session
from app.core.security import current_principal, decode_access_token, require_role
from app.models.aptitude import (
    AptitudeArenaMatch,
    AptitudeArenaParticipant,
    AptitudeBookmark,
    AptitudeCategory,
    AptitudeCompanyPattern,
    AptitudeQuestion,
    AptitudeQuestionReport,
    AptitudeRevisionItem,
    AptitudeRoadmap,
    AptitudeSession,
    AptitudeTestConfig,
    AptitudeTopic,
    AptitudeTournament,
    AptitudeTournamentRegistration,
    QuestionSource,
)
from app.models.domain import Academician, Admin, Role, Student
from app.schemas.aptitude import (
    AdminCompanyPatternUpdateRequest,
    AdminCSVImportRequest,
    AdminLLMGenerateRequest,
    AdminQuestionCreateRequest,
    AdminQuestionUpdateRequest,
    AnswerFeedbackOut,
    AptitudeCategoryOut,
    AptitudeCompanyPatternOut,
    AptitudeSessionOut,
    AptitudeTestConfigOut,
    AptitudeTopicOut,
    ArenaAnswerRequest,
    ArenaChallengeRequest,
    ArenaRoomCreateRequest,
    ArenaRoomJoinRequest,
    BookmarkToggleRequest,
    QuestionReportRequest,
    RevisionReviewRequest,
    RoadmapUpdateRequest,
    StartMockTestRequest,
    StartPracticeRequest,
    SubmitAnswerRequest,
    SubmitSessionRequest,
    TutorMessageOut,
    TutorQueryRequest,
)
from app.services.aptitude_arena_service import (
    create_1v1_challenge,
    create_private_room,
    get_arena_overview,
    join_private_room,
    join_ranked_matchmaking,
    respond_to_challenge,
    serialize_match,
    start_private_room,
    submit_arena_answer,
)
from app.services.aptitude_assessment_service import (
    finalize_session,
    get_student_session,
    list_recruiter_verified_aptitude,
    save_or_grade_answer,
    start_daily_challenge_session,
    start_mock_test_session,
    start_practice_session,
)
from app.services.aptitude_generators import GeneratedQuestion
from app.services.aptitude_learning_service import (
    build_analytics_report,
    build_dashboard_summary,
    build_personalized_roadmap,
    get_or_create_daily_challenge,
    schedule_revision_item,
)
from app.services.aptitude_question_bank_service import (
    ensure_taxonomy_and_registries,
    generate_llm_questions_batch,
    get_question_bank_stats,
    get_question_versions,
    ingest_generated_question,
    list_open_reports,
    preview_or_import_csv,
    run_question_replenishment,
    toggle_question_source,
    update_question_with_version,
)
from app.services.aptitude_realtime import ARENA_INSTANCE_ID, arena_hub
from app.services.aptitude_taxonomy import DIFFICULTY_LABELS
from app.services.aptitude_tutor_service import ask_aptitude_tutor
from app.services.rate_limit_service import enforce_rate_limit

router = APIRouter(prefix="/aptitude", tags=["aptitude"])

StudentDep = Annotated[Student, Depends(require_role("student"))]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
FacultyOrAdminDep = Annotated[
    Academician | Admin,
    Depends(require_role("academician", "admin")),
]


# ---------------------------------------------------------------------------
# Taxonomy, Sources & Dashboard
# ---------------------------------------------------------------------------


@router.get("/categories", response_model=list[AptitudeCategoryOut])
async def get_categories(session: SessionDep) -> list[AptitudeCategoryOut]:
    cats = list(
        (await session.scalars(select(AptitudeCategory).order_by(AptitudeCategory.display_order))).all()
    )
    topics = list(
        (await session.scalars(select(AptitudeTopic).order_by(AptitudeTopic.display_order))).all()
    )
    counts_rows = (
        await session.execute(
            select(AptitudeQuestion.topic_id, func.count(AptitudeQuestion.id))
            .where(AptitudeQuestion.status == "approved")
            .group_by(AptitudeQuestion.topic_id)
        )
    ).all()
    topic_counts = {tid: int(cnt) for tid, cnt in counts_rows}
    topics_by_cat: dict[uuid.UUID, list[AptitudeTopicOut]] = {}
    for t in topics:
        topics_by_cat.setdefault(t.category_id, []).append(
            AptitudeTopicOut(
                id=t.id,
                category_id=t.category_id,
                slug=t.slug,
                name=t.name,
                subtopics=list(t.subtopics or []),
                approved_count=topic_counts.get(t.id, 0),
            )
        )
    out: list[AptitudeCategoryOut] = []
    for c in cats:
        t_list = topics_by_cat.get(c.id, [])
        out.append(
            AptitudeCategoryOut(
                id=c.id,
                slug=c.slug,
                name=c.name,
                description=c.description,
                display_order=c.display_order,
                approved_count=sum(x.approved_count for x in t_list),
                topics=t_list,
            )
        )
    return out


@router.get("/dashboard")
async def get_dashboard(student: StudentDep, session: SessionDep) -> dict[str, Any]:
    return await build_dashboard_summary(session, student.id)


@router.post("/daily-challenge/start", response_model=AptitudeSessionOut)
async def start_daily_challenge(student: StudentDep, session: SessionDep) -> AptitudeSessionOut:
    daily = await get_or_create_daily_challenge(session)
    if daily is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Daily challenge is not available yet.")
    return await start_daily_challenge_session(session, student.id, uuid.UUID(daily["question_id"]))


# ---------------------------------------------------------------------------
# Practice & Mock Tests
# ---------------------------------------------------------------------------


@router.post("/practice/start", response_model=AptitudeSessionOut)
async def start_practice(
    payload: StartPracticeRequest, student: StudentDep, session: SessionDep
) -> AptitudeSessionOut:
    return await start_practice_session(session, student.id, payload)


@router.get("/tests/configs", response_model=list[AptitudeTestConfigOut])
async def list_test_configs(session: SessionDep) -> list[AptitudeTestConfigOut]:
    rows = (
        await session.scalars(
            select(AptitudeTestConfig)
            .where(AptitudeTestConfig.is_active.is_(True))
            .order_by(AptitudeTestConfig.is_verified_assessment.desc(), AptitudeTestConfig.created_at.desc())
        )
    ).all()
    return [AptitudeTestConfigOut.model_validate(r) for r in rows]


@router.get("/company-patterns", response_model=list[AptitudeCompanyPatternOut])
async def list_company_patterns(session: SessionDep) -> list[AptitudeCompanyPatternOut]:
    rows = (
        await session.scalars(
            select(AptitudeCompanyPattern).order_by(AptitudeCompanyPattern.company_name)
        )
    ).all()
    return [AptitudeCompanyPatternOut.model_validate(r) for r in rows]


@router.post("/tests/start", response_model=AptitudeSessionOut)
async def start_mock_test(
    payload: StartMockTestRequest, student: StudentDep, session: SessionDep
) -> AptitudeSessionOut:
    return await start_mock_test_session(session, student.id, payload)


@router.get("/sessions")
async def list_my_sessions(
    student: StudentDep,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[dict[str, Any]]:
    rows = (
        await session.scalars(
            select(AptitudeSession)
            .where(AptitudeSession.student_id == student.id)
            .order_by(AptitudeSession.started_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": str(s.id),
            "mode": s.mode,
            "title": s.title,
            "status": s.status,
            "total_questions": s.total_questions,
            "correct_count": s.correct_count,
            "incorrect_count": s.incorrect_count,
            "skipped_count": s.skipped_count,
            "raw_score": s.raw_score,
            "max_score": s.max_score,
            "percentage": s.percentage,
            "is_verified_assessment": s.is_verified_assessment,
            "verification_status": s.verification_status,
            "integrity_review_status": s.integrity_review_status,
            "evidence_id": str(s.evidence_id) if s.evidence_id else None,
            "started_at": s.started_at.isoformat(),
            "submitted_at": s.submitted_at.isoformat() if s.submitted_at else None,
        }
        for s in rows
    ]


@router.get("/sessions/{session_id}", response_model=AptitudeSessionOut)
async def fetch_session(
    session_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> AptitudeSessionOut:
    return await get_student_session(session, student.id, session_id)


@router.post("/sessions/{session_id}/answer", response_model=AnswerFeedbackOut)
async def submit_answer(
    session_id: uuid.UUID,
    payload: SubmitAnswerRequest,
    student: StudentDep,
    session: SessionDep,
) -> AnswerFeedbackOut:
    return await save_or_grade_answer(session, student.id, session_id, payload)


@router.post("/sessions/{session_id}/submit", response_model=AptitudeSessionOut)
async def submit_session(
    session_id: uuid.UUID,
    payload: SubmitSessionRequest,
    student: StudentDep,
    session: SessionDep,
) -> AptitudeSessionOut:
    return await finalize_session(
        session,
        student.id,
        session_id,
        idempotency_key=payload.idempotency_key,
        proctoring_session_id=payload.proctoring_session_id,
    )


# ---------------------------------------------------------------------------
# Bookmarks, Reports, Revision, Roadmap, Analytics & AI Tutor
# ---------------------------------------------------------------------------


@router.post("/questions/{question_id}/bookmark")
async def toggle_bookmark(
    question_id: uuid.UUID,
    payload: BookmarkToggleRequest,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, bool]:
    existing = await session.scalar(
        select(AptitudeBookmark).where(
            AptitudeBookmark.student_id == student.id,
            AptitudeBookmark.question_id == question_id,
        )
    )
    if existing is not None:
        await session.delete(existing)
        await session.commit()
        return {"bookmarked": False}
    q = await session.get(AptitudeQuestion, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    session.add(AptitudeBookmark(student_id=student.id, question_id=question_id, note=payload.note))
    await session.commit()
    return {"bookmarked": True}


@router.post("/questions/{question_id}/report", status_code=status.HTTP_201_CREATED)
async def report_question(
    question_id: uuid.UUID,
    payload: QuestionReportRequest,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, str]:
    q = await session.get(AptitudeQuestion, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    rep = AptitudeQuestionReport(
        question_id=question_id,
        student_id=student.id,
        reason=payload.reason,
        details=payload.details,
        status="open",
    )
    session.add(rep)
    await session.commit()
    return {"id": str(rep.id), "status": rep.status}


@router.get("/revision")
async def get_revision_queue(
    student: StudentDep,
    session: SessionDep,
    filter_by: Annotated[str, Query(max_length=32)] = "all",
) -> dict[str, Any]:
    rev_rows = list(
        (
            await session.scalars(
                select(AptitudeRevisionItem)
                .where(AptitudeRevisionItem.student_id == student.id)
                .order_by(AptitudeRevisionItem.priority_score.desc(), AptitudeRevisionItem.next_review_at.asc())
                .limit(100)
            )
        ).all()
    )
    bm_rows = list(
        (
            await session.scalars(
                select(AptitudeBookmark).where(AptitudeBookmark.student_id == student.id)
            )
        ).all()
    )
    bm_ids = {b.question_id for b in bm_rows}
    all_q_ids = list({r.question_id for r in rev_rows} | bm_ids)
    q_map = (
        {
            q.id: q
            for q in (
                await session.scalars(select(AptitudeQuestion).where(AptitudeQuestion.id.in_(all_q_ids)))
            ).all()
        }
        if all_q_ids
        else {}
    )
    cats = {c.id: c.name for c in (await session.scalars(select(AptitudeCategory))).all()}
    topics = {t.id: t.name for t in (await session.scalars(select(AptitudeTopic))).all()}
    now = datetime.now(UTC)

    items: list[dict[str, Any]] = []
    for r in rev_rows:
        q = q_map.get(r.question_id)
        if q is None:
            continue
        if filter_by == "incorrect" and r.reason != "incorrect":
            continue
        if filter_by == "skipped" and r.reason != "skipped":
            continue
        if filter_by == "due":
            nra = r.next_review_at if r.next_review_at.tzinfo else r.next_review_at.replace(tzinfo=UTC)
            if nra > now + timedelta(days=1) or r.understood:
                continue
        if filter_by == "bookmarked" and r.question_id not in bm_ids:
            continue
        items.append(
            {
                "question_id": str(q.id),
                "topic_id": str(q.topic_id),
                "category_name": cats.get(q.category_id, ""),
                "topic_name": topics.get(q.topic_id, ""),
                "difficulty": q.difficulty,
                "difficulty_label": DIFFICULTY_LABELS.get(q.difficulty, "Medium"),
                "prompt": q.prompt,
                "explanation": q.explanation,
                "reason": r.reason,
                "interval_days": r.interval_days,
                "repetitions": r.repetitions,
                "priority_score": r.priority_score,
                "understood": r.understood,
                "is_bookmarked": r.question_id in bm_ids,
                "next_review_at": r.next_review_at.isoformat(),
            }
        )

    # Also include bookmarked items not yet in revision queue
    rev_q_ids = {r.question_id for r in rev_rows}
    if filter_by in ("all", "bookmarked"):
        for b in bm_rows:
            if b.question_id in rev_q_ids:
                continue
            q = q_map.get(b.question_id)
            if q is None:
                continue
            items.append(
                {
                    "question_id": str(q.id),
                    "topic_id": str(q.topic_id),
                    "category_name": cats.get(q.category_id, ""),
                    "topic_name": topics.get(q.topic_id, ""),
                    "difficulty": q.difficulty,
                    "difficulty_label": DIFFICULTY_LABELS.get(q.difficulty, "Medium"),
                    "prompt": q.prompt,
                    "explanation": q.explanation,
                    "reason": "bookmarked",
                    "interval_days": 1,
                    "repetitions": 0,
                    "priority_score": 0.5,
                    "understood": False,
                    "is_bookmarked": True,
                    "next_review_at": now.isoformat(),
                }
            )
    return {"items": items, "total": len(items)}


@router.post("/revision/{question_id}")
async def update_revision_item(
    question_id: uuid.UUID,
    payload: RevisionReviewRequest,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, Any]:
    item = await schedule_revision_item(
        session,
        student_id=student.id,
        question_id=question_id,
        reason="review",
        recalled_correctly=bool(payload.recalled_correctly if payload.recalled_correctly is not None else payload.understood),
        response_time_ms=payload.response_time_ms,
    )
    if payload.understood is not None:
        item.understood = payload.understood
    await session.commit()
    return {
        "question_id": str(question_id),
        "understood": item.understood,
        "interval_days": item.interval_days,
        "next_review_at": item.next_review_at.isoformat(),
    }


@router.get("/analytics")
async def get_analytics(
    student: StudentDep,
    session: SessionDep,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    topic_id: Annotated[uuid.UUID | None, Query()] = None,
    difficulty: Annotated[int | None, Query(ge=1, le=5)] = None,
    mode: Annotated[str | None, Query(max_length=32)] = None,
    days: Annotated[int | None, Query(ge=1, le=365)] = None,
) -> dict[str, Any]:
    return await build_analytics_report(
        session,
        student.id,
        category_id=category_id,
        topic_id=topic_id,
        difficulty=difficulty,
        mode=mode,
        days=days,
    )


@router.get("/roadmap")
async def fetch_roadmap(student: StudentDep, session: SessionDep) -> dict[str, Any]:
    return await build_personalized_roadmap(session, student.id)


@router.put("/roadmap")
async def save_roadmap(
    payload: RoadmapUpdateRequest, student: StudentDep, session: SessionDep
) -> dict[str, Any]:
    roadmap = await session.get(AptitudeRoadmap, student.id)
    if roadmap is None:
        roadmap = AptitudeRoadmap(student_id=student.id)
        session.add(roadmap)
    roadmap.target_companies = payload.target_companies
    roadmap.target_roles = payload.target_roles
    roadmap.placement_date = payload.placement_date
    roadmap.daily_study_minutes = payload.daily_study_minutes
    await session.commit()
    return await build_personalized_roadmap(session, student.id)


@router.post("/tutor", response_model=TutorMessageOut)
async def query_tutor(
    payload: TutorQueryRequest, student: StudentDep, session: SessionDep
) -> TutorMessageOut:
    settings = get_settings()
    await enforce_rate_limit(
        "aptitude_tutor", str(student.id), settings.aptitude_tutor_rate_limit_per_minute
    )
    return await ask_aptitude_tutor(session, student.id, payload)


# ---------------------------------------------------------------------------
# Arena Endpoints & Authenticated WebSocket
# ---------------------------------------------------------------------------


@router.get("/arena/overview")
async def arena_overview(student: StudentDep, session: SessionDep) -> dict[str, Any]:
    return await get_arena_overview(session, student.id)


@router.post("/arena/challenge")
async def arena_challenge(
    payload: ArenaChallengeRequest, student: StudentDep, session: SessionDep
) -> dict[str, Any]:
    return await create_1v1_challenge(session, student, payload)


@router.post("/arena/matches/{match_id}/respond")
async def arena_respond(
    match_id: uuid.UUID,
    student: StudentDep,
    session: SessionDep,
    accept: Annotated[bool, Query()] = True,
) -> dict[str, Any]:
    return await respond_to_challenge(session, student.id, match_id, accept=accept)


@router.post("/arena/matchmaking/join")
async def arena_matchmaking_join(
    student: StudentDep,
    session: SessionDep,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    return await join_ranked_matchmaking(session, student.id, category_id=category_id)


@router.get("/arena/matches/{match_id}")
async def arena_get_match(
    match_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, Any]:
    match = await session.get(AptitudeArenaMatch, match_id)
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Match not found.")
    part = await session.scalar(
        select(AptitudeArenaParticipant).where(
            AptitudeArenaParticipant.match_id == match_id,
            AptitudeArenaParticipant.student_id == student.id,
        )
    )
    if part is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not a participant in this match.")
    return await serialize_match(session, match, viewer_id=student.id)


@router.post("/arena/matches/{match_id}/answer")
async def arena_submit_answer(
    match_id: uuid.UUID,
    payload: ArenaAnswerRequest,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, Any]:
    return await submit_arena_answer(session, student.id, match_id, payload)


@router.post("/arena/tournaments/{tournament_id}/register")
async def arena_register_tournament(
    tournament_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, Any]:
    tourn = await session.get(AptitudeTournament, tournament_id)
    if tourn is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tournament not found.")
    now = datetime.now(UTC)
    ends = tourn.ends_at if tourn.ends_at.tzinfo else tourn.ends_at.replace(tzinfo=UTC)
    if now > ends:
        raise HTTPException(status.HTTP_409_CONFLICT, "Tournament has ended.")
    reg = await session.scalar(
        select(AptitudeTournamentRegistration).where(
            AptitudeTournamentRegistration.tournament_id == tournament_id,
            AptitudeTournamentRegistration.student_id == student.id,
        )
    )
    if reg is None:
        match = AptitudeArenaMatch(
            mode="tournament",
            status="active",
            category_id=tourn.category_id,
            question_ids=list(tourn.question_ids or []),
            duration_seconds=tourn.duration_minutes * 60,
            created_by_id=student.id,
            tournament_id=tourn.id,
            started_at=now,
            ends_at=min(ends, now + timedelta(minutes=tourn.duration_minutes)),
        )
        session.add(match)
        await session.flush()
        session.add(
            AptitudeArenaParticipant(match_id=match.id, student_id=student.id, invite_status="accepted")
        )
        reg = AptitudeTournamentRegistration(
            tournament_id=tournament_id, student_id=student.id, match_id=match.id
        )
        session.add(reg)
        await session.commit()
    return {"registered": True, "match_id": str(reg.match_id) if reg.match_id else None}


@router.post("/arena/rooms")
async def arena_create_room(
    payload: ArenaRoomCreateRequest, student: StudentDep, session: SessionDep
) -> dict[str, Any]:
    return await create_private_room(session, student.id, payload)


@router.post("/arena/rooms/join")
async def arena_join_room(
    payload: ArenaRoomJoinRequest, student: StudentDep, session: SessionDep
) -> dict[str, Any]:
    return await join_private_room(session, student.id, payload.invite_code)


@router.post("/arena/rooms/{room_id}/start")
async def arena_start_room(
    room_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, Any]:
    return await start_private_room(session, student.id, room_id)


@router.websocket("/arena/ws/{match_id}")
async def arena_websocket(
    websocket: WebSocket,
    match_id: uuid.UUID,
    token: Annotated[str | None, Query()] = None,
) -> None:
    await websocket.accept()
    if not token:
        await websocket.close(code=4401)
        return
    try:
        student_id, role = decode_access_token(token)
    except (HTTPException, ValueError):
        await websocket.close(code=4401)
        return
    if role != Role.student.value:
        await websocket.close(code=4401)
        return

    async with SessionLocal() as db:
        part = await db.scalar(
            select(AptitudeArenaParticipant).where(
                AptitudeArenaParticipant.match_id == match_id,
                AptitudeArenaParticipant.student_id == student_id,
            )
        )
        if part is None:
            await websocket.close(code=4403)
            return

    await arena_hub.register(match_id, websocket)
    await websocket.send_text(json.dumps({"type": "connected", "match_id": str(match_id)}))

    stop_redis = asyncio.Event()
    settings = get_settings()
    redis_task: asyncio.Task[None] | None = None
    if settings.redis_url:
        redis_url = settings.redis_url

        async def _listen() -> None:
            try:
                client = Redis.from_url(redis_url, socket_connect_timeout=1.0)
                pubsub = client.pubsub()
                await pubsub.subscribe(f"skill-passport:arena:match:{match_id}")
                try:
                    while not stop_redis.is_set():
                        msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.25)
                        if not msg:
                            await asyncio.sleep(0.05)
                            continue
                        raw = msg.get("data")
                        if isinstance(raw, bytes):
                            raw = raw.decode()
                        if not isinstance(raw, str):
                            continue
                        parsed = json.loads(raw)
                        if parsed.get("origin") == ARENA_INSTANCE_ID:
                            continue
                        await websocket.send_text(raw)
                finally:
                    await pubsub.aclose()
                    await client.aclose()
            except (asyncio.CancelledError, RedisError, OSError, WebSocketDisconnect, ValueError):
                return

        redis_task = asyncio.create_task(_listen())

    try:
        while True:
            raw_text = await websocket.receive_text()
            if raw_text == "ping" or '"ping"' in raw_text:
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        pass
    finally:
        stop_redis.set()
        if redis_task is not None:
            redis_task.cancel()
        await arena_hub.unregister(match_id, websocket)


# ---------------------------------------------------------------------------
# Recruiter Verified Aptitude Evidence (Authorized + Consent-Gated)
# ---------------------------------------------------------------------------


@router.get("/recruiter/candidates/{student_id}/verified")
async def recruiter_verified_aptitude(
    student_id: uuid.UUID,
    session: SessionDep,
    principal: Annotated[Any, Depends(current_principal)],
) -> dict[str, Any]:
    if not isinstance(principal, object) or principal.__class__.__name__ not in ("Recruiter", "Admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Recruiter or admin role required.")
    return await list_recruiter_verified_aptitude(session, student_id)


# ---------------------------------------------------------------------------
# Faculty / Authorized Admin Question Bank Management
# ---------------------------------------------------------------------------


@router.get("/admin/questions")
async def admin_list_questions(
    actor: FacultyOrAdminDep,
    session: SessionDep,
    status_filter: Annotated[str | None, Query(max_length=32)] = None,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    _ = actor
    stmt = select(AptitudeQuestion).order_by(AptitudeQuestion.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(AptitudeQuestion.status == status_filter)
    if category_id:
        stmt = stmt.where(AptitudeQuestion.category_id == category_id)
    rows = (await session.scalars(stmt)).all()
    cats = {c.id: c.name for c in (await session.scalars(select(AptitudeCategory))).all()}
    tops = {t.id: t.name for t in (await session.scalars(select(AptitudeTopic))).all()}
    return {
        "items": [
            {
                "id": str(q.id),
                "category_name": cats.get(q.category_id, ""),
                "topic_name": tops.get(q.topic_id, ""),
                "difficulty": q.difficulty,
                "question_type": q.question_type,
                "status": q.status,
                "prompt": q.prompt,
                "license_name": q.license_name,
                "verified_for_proctored": q.verified_for_proctored,
                "usage_count": q.usage_count,
                "accuracy": round((q.correct_count / q.usage_count) * 100.0, 1) if q.usage_count else None,
                "version": q.version,
                "generation_method": q.generation_method,
            }
            for q in rows
        ],
        "total": int((await session.scalar(select(func.count(AptitudeQuestion.id)))) or 0),
    }


@router.post("/admin/questions", status_code=status.HTTP_201_CREATED)
async def admin_create_question(
    payload: AdminQuestionCreateRequest,
    actor: FacultyOrAdminDep,
    session: SessionDep,
) -> dict[str, Any]:
    cat_map, topic_map, source_map = await ensure_taxonomy_and_registries(session)
    opt_tuples = [
        (str(o.get("option_key") or ""), str(o.get("label") or ""), bool(o.get("is_correct")))
        for o in payload.options
    ]
    cand = GeneratedQuestion(
        category_slug=payload.category_slug,
        topic_slug=payload.topic_slug,
        subtopic=payload.subtopic,
        difficulty=payload.difficulty,
        question_type=payload.question_type,
        prompt=payload.prompt,
        options=opt_tuples,
        correct_answer=payload.correct_answer,
        explanation=payload.explanation,
        alternative_methods=[],
        shortcut_methods=payload.shortcut_methods,
        concept_tags=[payload.topic_slug],
        estimated_seconds=payload.estimated_seconds,
        template_slug="faculty-manual",
        generation_params={},
        code_snippet=payload.code_snippet,
        code_language=payload.code_language,
        source_slug="faculty-author",
        verified_for_proctored=payload.verified_for_proctored,
    )
    q, tag = await ingest_generated_question(
        session,
        cand,
        cat_map=cat_map,
        topic_map=topic_map,
        source_map=source_map,
        created_by_role="admin" if isinstance(actor, Admin) else "academician",
        created_by_id=actor.id,
    )
    if q is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Question rejected by validation pipeline ({tag}).")
    await session.commit()
    return {"id": str(q.id), "status": q.status, "outcome": tag}


@router.patch("/admin/questions/{question_id}")
async def admin_update_question(
    question_id: uuid.UUID,
    payload: AdminQuestionUpdateRequest,
    actor: FacultyOrAdminDep,
    session: SessionDep,
) -> dict[str, Any]:
    try:
        q = await update_question_with_version(
            session,
            question_id,
            payload.model_dump(exclude_none=True, exclude={"change_note"}),
            actor_id=actor.id,
            actor_role="admin" if isinstance(actor, Admin) else "academician",
            change_note=payload.change_note,
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    await session.commit()
    return {"id": str(q.id), "status": q.status, "version": q.version}


@router.post("/admin/questions/import-csv")
async def admin_import_csv(
    payload: AdminCSVImportRequest,
    actor: FacultyOrAdminDep,
    session: SessionDep,
) -> dict[str, Any]:
    res = await preview_or_import_csv(
        session,
        payload.csv_text,
        commit=payload.commit,
        actor_id=actor.id,
        actor_role="admin" if isinstance(actor, Admin) else "academician",
    )
    if payload.commit:
        await session.commit()
    return res


@router.post("/admin/questions/generate-llm")
async def admin_generate_llm(
    payload: AdminLLMGenerateRequest,
    actor: FacultyOrAdminDep,
    session: SessionDep,
) -> dict[str, Any]:
    job = await generate_llm_questions_batch(
        session,
        category_slug=payload.category_slug,
        topic_slug=payload.topic_slug,
        difficulty=payload.difficulty,
        count=payload.count,
        actor_id=actor.id,
    )
    await session.commit()
    return {
        "job_id": str(job.id),
        "status": job.status,
        "created_count": job.created_count,
        "duplicate_count": job.duplicate_count,
        "rejected_count": job.rejected_count,
        "error_message": job.error_message,
    }


@router.post("/admin/questions/replenish")
async def admin_replenish(
    actor: FacultyOrAdminDep,
    session: SessionDep,
    count: Annotated[int, Query(ge=5, le=100)] = 20,
) -> dict[str, Any]:
    _ = actor
    res = await run_question_replenishment(session, batch_per_run=count, run_external_providers=True)
    await session.commit()
    return res


@router.get("/admin/sources")
async def admin_list_sources(actor: FacultyOrAdminDep, session: SessionDep) -> list[dict[str, Any]]:
    _ = actor
    rows = (await session.scalars(select(QuestionSource).order_by(QuestionSource.name))).all()
    return [
        {
            "id": str(s.id),
            "slug": s.slug,
            "name": s.name,
            "source_type": s.source_type,
            "license_name": s.license_name,
            "attribution_text": s.attribution_text,
            "is_enabled": s.is_enabled,
            "target_weight_pct": s.target_weight_pct,
            "consecutive_failures": s.consecutive_failures,
            "last_synced_at": s.last_synced_at.isoformat() if s.last_synced_at else None,
        }
        for s in rows
    ]


@router.get("/admin/reports")
async def admin_list_reports(actor: FacultyOrAdminDep, session: SessionDep) -> list[dict[str, Any]]:
    _ = actor
    reports = await list_open_reports(session)
    return [
        {
            "id": str(r.id),
            "question_id": str(r.question_id),
            "reason": r.reason,
            "details": r.details,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in reports
    ]


@router.get("/admin/stats")
async def admin_question_bank_stats(actor: FacultyOrAdminDep, session: SessionDep) -> dict[str, Any]:
    _ = actor
    return await get_question_bank_stats(session)


@router.get("/admin/questions/{question_id}/versions")
async def admin_question_versions(
    question_id: uuid.UUID, actor: FacultyOrAdminDep, session: SessionDep
) -> list[dict[str, Any]]:
    _ = actor
    rows = await get_question_versions(session, question_id)
    return [
        {
            "id": str(v.id),
            "version": v.version,
            "change_note": v.change_note,
            "snapshot": v.snapshot,
            "created_at": v.created_at.isoformat(),
        }
        for v in rows
    ]


@router.post("/admin/sources/{source_id}/toggle")
async def admin_toggle_source(
    source_id: uuid.UUID,
    actor: FacultyOrAdminDep,
    session: SessionDep,
    is_enabled: Annotated[bool, Query()] = True,
) -> dict[str, Any]:
    try:
        src = await toggle_question_source(
            session,
            source_id,
            is_enabled,
            actor_id=actor.id,
            actor_role="admin" if isinstance(actor, Admin) else "academician",
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    await session.commit()
    return {"id": str(src.id), "slug": src.slug, "is_enabled": src.is_enabled}


@router.patch("/admin/company-patterns/{pattern_id}")
async def admin_update_company_pattern(
    pattern_id: uuid.UUID,
    payload: AdminCompanyPatternUpdateRequest,
    actor: FacultyOrAdminDep,
    session: SessionDep,
) -> AptitudeCompanyPatternOut:
    _ = actor
    pat = await session.get(AptitudeCompanyPattern, pattern_id)
    if pat is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Company pattern not found.")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(pat, k, v)
    if payload.is_verified is True:
        pat.last_verified_at = datetime.now(UTC)
    await session.commit()
    return AptitudeCompanyPatternOut.model_validate(pat)
