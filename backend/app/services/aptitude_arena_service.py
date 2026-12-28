"""Competitive Aptitude Arena Service: 1v1 Battles, Ranked Elo Matchmaking,
Daily Tournaments, Private Rooms, and Server-Authoritative Scoring.
"""

from __future__ import annotations

import random
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.aptitude import (
    AptitudeArenaMatch,
    AptitudeArenaParticipant,
    AptitudeArenaResponse,
    AptitudeCategory,
    AptitudePrivateRoom,
    AptitudeQuestion,
    AptitudeRating,
    AptitudeRatingHistory,
    AptitudeTopic,
    AptitudeTournament,
    AptitudeTournamentRegistration,
)
from app.models.domain import Student
from app.schemas.aptitude import (
    AptitudeOptionSafeOut,
    AptitudeQuestionSafeOut,
    ArenaAnswerRequest,
    ArenaChallengeRequest,
    ArenaRoomCreateRequest,
)
from app.services.aptitude_assessment_service import evaluate_answer
from app.services.aptitude_realtime import arena_hub
from app.services.aptitude_taxonomy import DIFFICULTY_LABELS
from app.services.social_notification_service import create_social_notification
from app.services.social_privacy_service import is_blocked_between

# In-process matchmaking queue fallback when Redis is absent in local/test mode
_LOCAL_MATCHMAKING_QUEUE: list[tuple[uuid.UUID, int, uuid.UUID | None, float]] = []


async def get_or_create_rating(session: AsyncSession, student_id: uuid.UUID) -> AptitudeRating:
    rating = await session.get(AptitudeRating, student_id)
    if rating is None:
        rating = AptitudeRating(
            student_id=student_id,
            rating=1200,
            peak_rating=1200,
            placement_matches_played=0,
            is_ranked=False,
            wins=0,
            losses=0,
            draws=0,
            current_streak=0,
        )
        session.add(rating)
    
    await session.flush()
    return rating


def compute_elo_delta(rating_a: int, rating_b: int, score_a: float, k_factor: int = 32) -> int:
    expected_a = 1.0 / (1.0 + 10.0 ** ((rating_b - rating_a) / 400.0))
    return round(k_factor * (score_a - expected_a))


async def _pick_arena_questions(
    session: AsyncSession,
    *,
    category_id: uuid.UUID | None,
    difficulty: int | None,
    count: int,
) -> list[str]:
    stmt = select(AptitudeQuestion.id).where(AptitudeQuestion.status == "approved")
    if category_id:
        stmt = stmt.where(AptitudeQuestion.category_id == category_id)
    if difficulty:
        stmt = stmt.where(AptitudeQuestion.difficulty == difficulty)
    else:
        # Ranked / standard Arena matches draw from competitive pools (Medium, Hard, Expert)
        stmt = stmt.where(AptitudeQuestion.difficulty >= 3)
    ids = list((await session.scalars(stmt.limit(300))).all())
    if not ids and not difficulty:
        # Graceful fallback only if competitive pool is empty in a tiny test fixture
        fb_stmt = select(AptitudeQuestion.id).where(AptitudeQuestion.status == "approved")
        if category_id:
            fb_stmt = fb_stmt.where(AptitudeQuestion.category_id == category_id)
        ids = list((await session.scalars(fb_stmt.limit(200))).all())
    if not ids and (category_id or difficulty):
        ids = list(
            (await session.scalars(select(AptitudeQuestion.id).where(AptitudeQuestion.status == "approved").limit(100))).all()
        )
    if not ids:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No approved questions available for Arena match.")
    random.shuffle(ids)
    return [str(qid) for qid in ids[:count]]


async def create_1v1_challenge(
    session: AsyncSession,
    challenger: Student,
    payload: ArenaChallengeRequest,
) -> dict[str, Any]:
    if payload.opponent_id == challenger.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot challenge yourself.")
    opponent = await session.get(Student, payload.opponent_id)
    if opponent is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Opponent not found.")
    if await is_blocked_between(session, challenger.id, opponent.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cannot challenge this user due to privacy/blocking restrictions.")

    q_ids = await _pick_arena_questions(
        session,
        category_id=payload.category_id,
        difficulty=payload.difficulty,
        count=payload.question_count,
    )
    match = AptitudeArenaMatch(
        mode="1v1",
        status="pending",
        category_id=payload.category_id,
        difficulty=payload.difficulty,
        question_ids=q_ids,
        duration_seconds=payload.duration_minutes * 60,
        created_by_id=challenger.id,
    )
    session.add(match)

    await session.flush()

    session.add_all(
        [
            AptitudeArenaParticipant(match_id=match.id, student_id=challenger.id, invite_status="accepted"),
            AptitudeArenaParticipant(match_id=match.id, student_id=opponent.id, invite_status="pending"),
        ]
    )
    await create_social_notification(
        session,
        recipient_id=opponent.id,
        actor_id=challenger.id,
        notification_type="collaboration_request",
        title="Aptitude Arena Challenge",
        body=f"{challenger.full_name} challenged you to a 1v1 Aptitude battle!",
        entity_type="aptitude_arena_match",
        entity_id=match.id,
        action_url="/upskill/aptitude",
    )
    await session.commit()
    return await serialize_match(session, match, viewer_id=challenger.id)


async def respond_to_challenge(
    session: AsyncSession,
    student_id: uuid.UUID,
    match_id: uuid.UUID,
    accept: bool,
) -> dict[str, Any]:
    match = await session.get(AptitudeArenaMatch, match_id)
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Match not found.")
    part = await session.scalar(
        select(AptitudeArenaParticipant).where(
            AptitudeArenaParticipant.match_id == match_id,
            AptitudeArenaParticipant.student_id == student_id,
        )
    )
    if part is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not a participant in this challenge.")
    if match.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Challenge is no longer pending.")

    if not accept:
        part.invite_status = "declined"
        match.status = "declined"
        await session.commit()
        await arena_hub.publish_match_event(match.id, "match.declined", {"by": str(student_id)})
        return await serialize_match(session, match, viewer_id=student_id)

    now = datetime.now(UTC)
    part.invite_status = "accepted"
    match.status = "active"
    match.started_at = now
    match.ends_at = now + timedelta(seconds=match.duration_seconds)
    await create_social_notification(
        session,
        recipient_id=match.created_by_id,
        actor_id=student_id,
        notification_type="collaboration_decision",
        title="Arena Challenge Accepted",
        body="Your 1v1 Aptitude Arena challenge was accepted and is now live!",
        entity_type="aptitude_arena_match",
        entity_id=match.id,
        action_url="/upskill/aptitude",
        dedupe_key=f"arena-accepted:{match.id}",
    )
    await session.commit()
    await arena_hub.publish_match_event(
        match.id,
        "match.started",
        {"started_at": now.isoformat(), "ends_at": match.ends_at.isoformat()},
    )
    return await serialize_match(session, match, viewer_id=student_id)


async def join_ranked_matchmaking(
    session: AsyncSession,
    student_id: uuid.UUID,
    category_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    my_rating = await get_or_create_rating(session, student_id)
    now_ts = datetime.now(UTC).timestamp()
    timeout_s = settings.aptitude_arena_matchmaking_timeout_seconds

    # Prune expired queue entries and prevent self-matching
    global _LOCAL_MATCHMAKING_QUEUE
    _LOCAL_MATCHMAKING_QUEUE = [
        entry for entry in _LOCAL_MATCHMAKING_QUEUE if (now_ts - entry[3]) <= timeout_s and entry[0] != student_id
    ]

    # Match against closest Elo peer who is not blocked
    best_idx: int | None = None
    best_diff = 999999
    for idx, (peer_id, peer_elo, peer_cat, _queued_at) in enumerate(_LOCAL_MATCHMAKING_QUEUE):
        if category_id and peer_cat and peer_cat != category_id:
            continue
        if await is_blocked_between(session, student_id, peer_id):
            continue
        diff = abs(peer_elo - my_rating.rating)
        if diff < best_diff:
            best_diff = diff
            best_idx = idx

    if best_idx is None:
        _LOCAL_MATCHMAKING_QUEUE.append((student_id, my_rating.rating, category_id, now_ts))
        await session.commit()
        return {"status": "queued", "rating": my_rating.rating, "timeout_seconds": timeout_s, "match": None}

    peer_id, peer_elo, peer_cat, _ = _LOCAL_MATCHMAKING_QUEUE.pop(best_idx)
    q_ids = await _pick_arena_questions(session, category_id=category_id or peer_cat, difficulty=None, count=6)
    now = datetime.now(UTC)
    match = AptitudeArenaMatch(
        mode="ranked",
        status="active",
        category_id=category_id or peer_cat,
        question_ids=q_ids,
        duration_seconds=360,
        created_by_id=student_id,
        started_at=now,
        ends_at=now + timedelta(seconds=360),
    )
    session.add(match)

    await session.flush()
    session.add_all(
        [
            AptitudeArenaParticipant(
                match_id=match.id, student_id=student_id, invite_status="accepted", rating_before=my_rating.rating
            ),
            AptitudeArenaParticipant(
                match_id=match.id, student_id=peer_id, invite_status="accepted", rating_before=peer_elo
            ),
        ]
    )
    await session.commit()
    return {"status": "matched", "rating": my_rating.rating, "match": await serialize_match(session, match, viewer_id=student_id)}


async def submit_arena_answer(
    session: AsyncSession,
    student_id: uuid.UUID,
    match_id: uuid.UUID,
    payload: ArenaAnswerRequest,
) -> dict[str, Any]:
    match = await session.get(AptitudeArenaMatch, match_id)
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Match not found.")
    if match.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, "Match is not active.")
    if match.ends_at is not None:
        exp = match.ends_at if match.ends_at.tzinfo else match.ends_at.replace(tzinfo=UTC)
        if datetime.now(UTC) > exp:
            await finalize_arena_match(session, match)
            raise HTTPException(status.HTTP_409_CONFLICT, "Match timer expired.")

    part = await session.scalar(
        select(AptitudeArenaParticipant).where(
            AptitudeArenaParticipant.match_id == match_id,
            AptitudeArenaParticipant.student_id == student_id,
        )
    )
    if part is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not a participant in this match.")
    if str(payload.question_id) not in [str(x) for x in (match.question_ids or [])]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Question does not belong to this match.")

    existing = await session.scalar(
        select(AptitudeArenaResponse).where(
            and_(
                AptitudeArenaResponse.match_id == match_id,
                AptitudeArenaResponse.student_id == student_id,
                AptitudeArenaResponse.question_id == payload.question_id,
            )
        )
    )
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Answer already submitted for this question.")

    q = await session.scalar(
        select(AptitudeQuestion)
        .where(AptitudeQuestion.id == payload.question_id)
        .options(selectinload(AptitudeQuestion.options))
    )
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")

    # Server-authoritative grading & speed bonus
    is_correct = evaluate_answer(q, payload.answer_payload)
    bounded_ms = max(0, min(payload.response_time_ms, match.duration_seconds * 1000))
    speed_bonus = max(0.0, round((1.0 - min(1.0, bounded_ms / 60_000.0)) * 5.0, 2)) if is_correct else 0.0
    points = (10.0 + speed_bonus) if is_correct else 0.0

    session.add(
        AptitudeArenaResponse(
            match_id=match_id,
            student_id=student_id,
            question_id=q.id,
            answer_payload=payload.answer_payload,
            is_correct=is_correct,
            points_awarded=points,
            response_time_ms=bounded_ms,
        )
    )
    part.answered_count += 1
    part.total_time_ms += bounded_ms
    if is_correct:
        part.correct_count += 1
    part.score = round(part.score + points, 2)

    await session.flush()

    # Check if all accepted participants finished every question
    all_parts = list(
        (
            await session.scalars(
                select(AptitudeArenaParticipant).where(AptitudeArenaParticipant.match_id == match_id)
            )
        ).all()
    )
    total_q = len(match.question_ids or [])
    if match.mode != "tournament" and all(p.answered_count >= total_q for p in all_parts):
        await finalize_arena_match(session, match)

    await session.commit()
    await arena_hub.publish_match_event(
        match_id,
        "score.updated",
        {
            "student_id": str(student_id),
            "score": part.score,
            "answered_count": part.answered_count,
            "status": match.status,
        },
    )
    return {
        "question_id": str(q.id),
        "is_correct": is_correct,
        "points_awarded": points,
        "total_score": part.score,
        "match_status": match.status,
    }


async def finalize_arena_match(session: AsyncSession, match: AptitudeArenaMatch) -> None:
    if match.status == "completed":
        return
    settings = get_settings()
    parts = list(
        (
            await session.scalars(
                select(AptitudeArenaParticipant).where(AptitudeArenaParticipant.match_id == match.id)
            )
        ).all()
    )
    parts.sort(key=lambda p: (-p.score, p.total_time_ms))
    match.status = "completed"
    match.completed_at = datetime.now(UTC)

    if (
        len(parts) >= 2
        and (parts[0].score > parts[1].score or parts[0].total_time_ms < parts[1].total_time_ms)
    ) or len(parts) == 1:
        match.winner_id = parts[0].student_id

    if match.mode == "ranked" and len(parts) == 2:
        r0 = await get_or_create_rating(session, parts[0].student_id)
        r1 = await get_or_create_rating(session, parts[1].student_id)
        is_draw = parts[0].score == parts[1].score and parts[0].total_time_ms == parts[1].total_time_ms
        s0, s1 = (0.5, 0.5) if is_draw else (1.0, 0.0)
        d0 = compute_elo_delta(r0.rating, r1.rating, s0, settings.aptitude_arena_k_factor)
        d1 = compute_elo_delta(r1.rating, r0.rating, s1, settings.aptitude_arena_k_factor)

        for p_row, r_row, delta, won in [(parts[0], r0, d0, not is_draw), (parts[1], r1, d1, False)]:
            before = r_row.rating
            after = max(400, before + delta)
            r_row.rating = after
            r_row.peak_rating = max(r_row.peak_rating, after)
            r_row.placement_matches_played += 1
            if r_row.placement_matches_played >= settings.aptitude_arena_placement_matches:
                r_row.is_ranked = True
            if is_draw:
                r_row.draws += 1
                r_row.current_streak = 0
            elif won:
                r_row.wins += 1
                r_row.current_streak += 1
            else:
                r_row.losses += 1
                r_row.current_streak = 0
            p_row.rating_before = before
            p_row.rating_after = after
            session.add(
                AptitudeRatingHistory(
                    student_id=r_row.student_id,
                    match_id=match.id,
                    rating_before=before,
                    rating_after=after,
                    delta=after - before,
                )
            )
    elif match.mode == "tournament" and match.tournament_id:
        for p_row in parts:
            reg = await session.scalar(
                select(AptitudeTournamentRegistration).where(
                    AptitudeTournamentRegistration.tournament_id == match.tournament_id,
                    AptitudeTournamentRegistration.student_id == p_row.student_id,
                )
            )
            if reg is not None:
                reg.score = max(reg.score, p_row.score)
                reg.total_time_ms = p_row.total_time_ms

    # Send notifications to both participants upon completion
    for p_row in parts:
        outcome_label = "Draw" if (match.winner_id is None) else ("Won" if match.winner_id == p_row.student_id else "Completed")
        await create_social_notification(
            session,
            recipient_id=p_row.student_id,
            actor_id=None,
            notification_type="collaboration_decision",
            title=f"Arena Match {outcome_label}",
            body=f"Your {match.mode} match ended with {p_row.score} pts ({p_row.correct_count} correct).",
            entity_type="aptitude_arena_match",
            entity_id=match.id,
            action_url="/upskill/aptitude",
            dedupe_key=f"arena-done:{match.id}:{p_row.student_id}",
        )

    await session.flush()


async def serialize_match(
    session: AsyncSession, match: AptitudeArenaMatch, *, viewer_id: uuid.UUID
) -> dict[str, Any]:
    parts = list(
        (
            await session.scalars(
                select(AptitudeArenaParticipant).where(AptitudeArenaParticipant.match_id == match.id)
            )
        ).all()
    )
    student_map = {
        s.id: s
        for s in (
            await session.scalars(select(Student).where(Student.id.in_([p.student_id for p in parts])))
        ).all()
    } if parts else {}
    q_ids = [uuid.UUID(str(x)) for x in (match.question_ids or [])]
    questions_out: list[dict[str, Any]] = []
    if q_ids and match.status in ("active", "completed"):
        q_rows = {
            q.id: q
            for q in (
                await session.scalars(
                    select(AptitudeQuestion)
                    .where(AptitudeQuestion.id.in_(q_ids))
                    .options(selectinload(AptitudeQuestion.options))
                )
            ).all()
        }
        cats = {c.id: c.name for c in (await session.scalars(select(AptitudeCategory))).all()}
        tops = {t.id: t.name for t in (await session.scalars(select(AptitudeTopic))).all()}
        for qid in q_ids:
            q = q_rows.get(qid)
            if q is None:
                continue
            safe = AptitudeQuestionSafeOut(
                id=q.id,
                category_id=q.category_id,
                category_name=cats.get(q.category_id, ""),
                topic_id=q.topic_id,
                topic_name=tops.get(q.topic_id, ""),
                subtopic=q.subtopic,
                difficulty=q.difficulty,
                difficulty_label=DIFFICULTY_LABELS.get(q.difficulty, "Medium"),
                question_type=q.question_type,
                prompt=q.prompt,
                code_snippet=q.code_snippet,
                code_language=q.code_language,
                chart_spec=q.chart_spec,
                estimated_seconds=q.estimated_seconds,
                options=[AptitudeOptionSafeOut(option_key=o.option_key, label=o.label) for o in q.options],
            )
            questions_out.append(safe.model_dump(mode="json"))

    parts.sort(key=lambda p: (-p.score, p.total_time_ms))
    return {
        "id": str(match.id),
        "mode": match.mode,
        "status": match.status,
        "duration_seconds": match.duration_seconds,
        "started_at": match.started_at.isoformat() if match.started_at else None,
        "ends_at": match.ends_at.isoformat() if match.ends_at else None,
        "winner_id": str(match.winner_id) if match.winner_id else None,
        "participants": [
            {
                "student_id": str(p.student_id),
                "full_name": student_map[p.student_id].full_name if p.student_id in student_map else "Student",
                "invite_status": p.invite_status,
                "score": p.score,
                "correct_count": p.correct_count,
                "answered_count": p.answered_count,
                "total_time_ms": p.total_time_ms,
                "rating_before": p.rating_before,
                "rating_after": p.rating_after,
            }
            for p in parts
        ],
        "questions": questions_out,
        "viewer_id": str(viewer_id),
    }


async def create_private_room(
    session: AsyncSession, host_id: uuid.UUID, payload: ArenaRoomCreateRequest
) -> dict[str, Any]:
    code = secrets.token_hex(3).upper()
    room = AptitudePrivateRoom(
        invite_code=code,
        name=payload.name.strip(),
        host_id=host_id,
        category_id=payload.category_id,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        duration_minutes=payload.duration_minutes,
        status="waiting",
        member_ids=[str(host_id)],
    )
    session.add(room)
    await session.commit()
    return {
        "id": str(room.id),
        "invite_code": room.invite_code,
        "name": room.name,
        "host_id": str(room.host_id),
        "status": room.status,
        "question_count": room.question_count,
        "duration_minutes": room.duration_minutes,
        "member_ids": room.member_ids,
        "match_id": str(room.match_id) if room.match_id else None,
    }


async def join_private_room(
    session: AsyncSession, student_id: uuid.UUID, invite_code: str
) -> dict[str, Any]:
    room = await session.scalar(
        select(AptitudePrivateRoom).where(AptitudePrivateRoom.invite_code == invite_code.strip().upper())
    )
    if room is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Private room not found.")
    if room.status != "waiting":
        raise HTTPException(status.HTTP_409_CONFLICT, "Room has already started.")
    if await is_blocked_between(session, room.host_id, student_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cannot join this room.")
    members = list(room.member_ids or [])
    if str(student_id) not in members:
        members.append(str(student_id))
        room.member_ids = members
        await session.commit()
    return {
        "id": str(room.id),
        "invite_code": room.invite_code,
        "name": room.name,
        "host_id": str(room.host_id),
        "status": room.status,
        "member_ids": room.member_ids,
        "match_id": str(room.match_id) if room.match_id else None,
    }


async def start_private_room(
    session: AsyncSession, host_id: uuid.UUID, room_id: uuid.UUID
) -> dict[str, Any]:
    room = await session.get(AptitudePrivateRoom, room_id)
    if room is None or room.host_id != host_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the room host can start the competition.")
    if room.status != "waiting":
        raise HTTPException(status.HTTP_409_CONFLICT, "Room is already active or completed.")
    q_ids = await _pick_arena_questions(
        session, category_id=room.category_id, difficulty=room.difficulty, count=room.question_count
    )
    now = datetime.now(UTC)
    match = AptitudeArenaMatch(
        mode="room",
        status="active",
        category_id=room.category_id,
        difficulty=room.difficulty,
        question_ids=q_ids,
        duration_seconds=room.duration_minutes * 60,
        created_by_id=host_id,
        started_at=now,
        ends_at=now + timedelta(minutes=room.duration_minutes),
    )
    session.add(match)

    await session.flush()
    for mid in room.member_ids or []:
        session.add(
            AptitudeArenaParticipant(match_id=match.id, student_id=uuid.UUID(str(mid)), invite_status="accepted")
        )
    room.match_id = match.id
    room.status = "active"
    await session.commit()
    return await serialize_match(session, match, viewer_id=host_id)


async def get_arena_overview(session: AsyncSession, student_id: uuid.UUID) -> dict[str, Any]:
    rating = await get_or_create_rating(session, student_id)
    leaderboard_rows = (
        await session.scalars(select(AptitudeRating).order_by(desc(AptitudeRating.rating)).limit(20))
    ).all()
    student_map = {
        s.id: s
        for s in (
            await session.scalars(
                select(Student).where(Student.id.in_([r.student_id for r in leaderboard_rows]))
            )
        ).all()
    } if leaderboard_rows else {}

    tournaments = list(
        (
            await session.scalars(
                select(AptitudeTournament).order_by(AptitudeTournament.starts_at.desc()).limit(10)
            )
        ).all()
    )
    my_regs = {
        r.tournament_id
        for r in (
            await session.scalars(
                select(AptitudeTournamentRegistration).where(
                    AptitudeTournamentRegistration.student_id == student_id
                )
            )
        ).all()
    }
    my_parts = list(
        (
            await session.scalars(
                select(AptitudeArenaParticipant).where(AptitudeArenaParticipant.student_id == student_id)
            )
        ).all()
    )
    my_match_ids = [p.match_id for p in my_parts]
    matches = (
        list(
            (
                await session.scalars(
                    select(AptitudeArenaMatch)
                    .where(AptitudeArenaMatch.id.in_(my_match_ids))
                    .order_by(AptitudeArenaMatch.created_at.desc())
                    .limit(15)
                )
            ).all()
        )
        if my_match_ids
        else []
    )
    rooms = list(
        (
            await session.scalars(
                select(AptitudePrivateRoom)
                .order_by(AptitudePrivateRoom.created_at.desc())
                .limit(10)
            )
        ).all()
    )
    my_rooms = [r for r in rooms if str(student_id) in [str(x) for x in (r.member_ids or [])]]

    return {
        "my_rating": {
            "rating": rating.rating,
            "peak_rating": rating.peak_rating,
            "is_ranked": rating.is_ranked,
            "placement_matches_played": rating.placement_matches_played,
            "wins": rating.wins,
            "losses": rating.losses,
            "draws": rating.draws,
            "current_streak": rating.current_streak,
        },
        "leaderboard": [
            {
                "rank": idx + 1,
                "student_id": str(r.student_id),
                "full_name": student_map[r.student_id].full_name if r.student_id in student_map else "Student",
                "rating": r.rating,
                "is_ranked": r.is_ranked,
                "wins": r.wins,
                "losses": r.losses,
            }
            for idx, r in enumerate(leaderboard_rows)
        ],
        "tournaments": [
            {
                "id": str(t.id),
                "title": t.title,
                "description": t.description,
                "question_count": t.question_count,
                "duration_minutes": t.duration_minutes,
                "starts_at": t.starts_at.isoformat(),
                "ends_at": t.ends_at.isoformat(),
                "status": t.status,
                "is_registered": t.id in my_regs,
            }
            for t in tournaments
        ],
        "recent_matches": [
            {
                "id": str(m.id),
                "mode": m.mode,
                "status": m.status,
                "winner_id": str(m.winner_id) if m.winner_id else None,
                "created_at": m.created_at.isoformat(),
            }
            for m in matches
        ],
        "my_rooms": [
            {
                "id": str(r.id),
                "invite_code": r.invite_code,
                "name": r.name,
                "status": r.status,
                "host_id": str(r.host_id),
                "member_count": len(r.member_ids or []),
                "match_id": str(r.match_id) if r.match_id else None,
            }
            for r in my_rooms
        ],
    }
