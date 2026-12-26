from __future__ import annotations

import math
import uuid
from collections import defaultdict
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.domain import Skill, Student, StudentAchievement, StudentSkill, VerificationTier
from app.models.social import (
    SocialBlock,
    SocialConnection,
    SocialFollow,
    SocialPost,
    SocialPrivacyPreference,
)
from app.schemas.social import (
    SocialAuthorSummary,
    SocialConnectionRequestOut,
    SocialNetworkOverviewOut,
    SocialNetworkUserOut,
    SocialPostOut,
    SocialPublicProfileOut,
)
from app.services.social_notification_service import create_social_notification
from app.services.social_privacy_service import (
    can_view_full_profile,
    get_blocked_user_ids,
    get_connected_user_ids,
    get_or_create_privacy_preferences,
    is_blocked_between,
    utc_now,
)
from app.services.social_realtime import realtime_hub


def _extract_career_sets(student: Student) -> tuple[set[str], set[str], list[str], str | None]:
    goals = student.career_goals if isinstance(student.career_goals, dict) else {}
    target_roles_raw = goals.get("target_roles") or goals.get("targetRoles") or []
    interests_raw = goals.get("interests") or goals.get("learning_objectives") or []
    if isinstance(target_roles_raw, str):
        target_roles_raw = [target_roles_raw]
    if isinstance(interests_raw, str):
        interests_raw = [interests_raw]
    roles_clean = [str(x).strip() for x in target_roles_raw if str(x).strip()]
    interests_clean = [str(x).strip() for x in interests_raw if str(x).strip()]
    headline = str(goals.get("headline")).strip() if goals.get("headline") else None
    if not headline and roles_clean:
        headline = f"Aspiring {roles_clean[0]}"
    return (
        {r.lower() for r in roles_clean},
        {i.lower() for i in interests_clean},
        roles_clean[:4],
        headline,
    )


def _cosine_similarity(vec_a: list[float] | None, vec_b: list[float] | None) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a <= 0 or norm_b <= 0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def _mean_embedding(vectors: list[list[float]]) -> list[float] | None:
    if not vectors:
        return None
    dim = len(vectors[0])
    valid = [v for v in vectors if isinstance(v, list) and len(v) == dim]
    if not valid:
        return None
    sums = [0.0] * dim
    for vec in valid:
        for idx, val in enumerate(vec):
            sums[idx] += float(val)
    count = float(len(valid))
    return [val / count for val in sums]


async def _load_student_skill_profiles(
    session: AsyncSession, student_ids: list[uuid.UUID]
) -> tuple[
    dict[uuid.UUID, list[str]],
    dict[uuid.UUID, int],
    dict[uuid.UUID, set[str]],
    dict[uuid.UUID, list[float] | None],
]:
    if not student_ids:
        return {}, {}, {}, {}
    rows = (
        await session.execute(
            select(
                StudentSkill.student_id,
                Skill.canonical_name,
                Skill.category,
                Skill.embedding,
                StudentSkill.verification_tier,
            )
            .join(Skill, Skill.id == StudentSkill.skill_id)
            .where(StudentSkill.student_id.in_(student_ids))
        )
    ).all()

    names_by_student: dict[uuid.UUID, list[str]] = defaultdict(list)
    seen_names: dict[uuid.UUID, set[str]] = defaultdict(set)
    verified_count: dict[uuid.UUID, int] = defaultdict(int)
    categories_by_student: dict[uuid.UUID, set[str]] = defaultdict(set)
    vectors_by_student: dict[uuid.UUID, list[list[float]]] = defaultdict(list)

    for sid, skill_name, category, embedding, tier in rows:
        if skill_name not in seen_names[sid]:
            seen_names[sid].add(skill_name)
            names_by_student[sid].append(skill_name)
        if tier in (VerificationTier.verified, VerificationTier.partially_verified):
            verified_count[sid] += 1
        if category:
            categories_by_student[sid].add(category.lower())
        if isinstance(embedding, list) and embedding:
            vectors_by_student[sid].append([float(x) for x in embedding])

    mean_vecs = {
        sid: _mean_embedding(vecs) for sid, vecs in vectors_by_student.items()
    }
    return names_by_student, verified_count, categories_by_student, mean_vecs


async def _load_relationships_map(
    session: AsyncSession, viewer_id: uuid.UUID
) -> tuple[
    dict[uuid.UUID, tuple[str, uuid.UUID]],  # peer_id -> (connection_status, conn_id)
    set[uuid.UUID],  # following_ids
    set[uuid.UUID],  # follower_ids
    dict[uuid.UUID, set[uuid.UUID]],  # adj map of accepted connections
]:
    conns = (
        await session.scalars(
            select(SocialConnection).where(
                SocialConnection.status.in_(["accepted", "pending"])
            )
        )
    ).all()

    status_map: dict[uuid.UUID, tuple[str, uuid.UUID]] = {}
    adj: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for conn in conns:
        if conn.status == "accepted":
            adj[conn.requester_id].add(conn.recipient_id)
            adj[conn.recipient_id].add(conn.requester_id)
        if conn.requester_id == viewer_id:
            st = "connected" if conn.status == "accepted" else "pending_sent"
            status_map[conn.recipient_id] = (st, conn.id)
        elif conn.recipient_id == viewer_id:
            st = "connected" if conn.status == "accepted" else "pending_received"
            status_map[conn.requester_id] = (st, conn.id)

    follows = (
        await session.scalars(
            select(SocialFollow).where(
                or_(
                    SocialFollow.follower_id == viewer_id,
                    SocialFollow.following_id == viewer_id,
                )
            )
        )
    ).all()
    following_ids = {f.following_id for f in follows if f.follower_id == viewer_id}
    follower_ids = {f.follower_id for f in follows if f.following_id == viewer_id}
    return status_map, following_ids, follower_ids, adj


def _compute_recommendation(
    viewer: Student,
    viewer_skills: list[str],
    viewer_categories: set[str],
    viewer_vec: list[float] | None,
    candidate: Student,
    cand_skills: list[str],
    cand_categories: set[str],
    cand_vec: list[float] | None,
    cand_verified_count: int,
    mutual_count: int,
) -> tuple[float, list[str]]:
    v_roles, v_interests, _, _ = _extract_career_sets(viewer)
    c_roles, c_interests, c_roles_list, _ = _extract_career_sets(candidate)

    v_skill_set = {s.lower() for s in viewer_skills}
    c_skill_set = {s.lower() for s in cand_skills}
    shared_skills = sorted(v_skill_set & c_skill_set)
    complementary_skills = sorted(c_skill_set - v_skill_set)

    score = 0.0
    reasons: list[str] = []

    shared_interests = sorted((v_interests | v_roles) & (c_interests | c_roles))
    if shared_interests:
        score += 0.30
        reasons.append(f"Both interested in {shared_interests[0].title()}")

    if v_roles and c_roles and (v_roles & c_roles):
        score += 0.22
        if not shared_interests:
            reasons.append("Similar career goals")
    elif c_roles_list and complementary_skills and shared_skills:
        score += 0.16

    if shared_skills and complementary_skills:
        score += 0.24
        reasons.append(
            f"Complementary {complementary_skills[0]} skills with shared {shared_skills[0]}"
        )
    elif complementary_skills and viewer_skills:
        score += 0.16
        reasons.append(f"Complementary expertise in {', '.join(complementary_skills[:2])}")
    elif shared_skills:
        score += 0.18
        reasons.append(f"Shared verified interest in {', '.join(shared_skills[:2])}")

    if (
        viewer.university
        and candidate.university
        and viewer.university.strip().lower() == candidate.university.strip().lower()
    ):
        score += 0.12
        reasons.append(f"Same campus: {candidate.university}")

    if cand_verified_count > 0:
        score += min(0.14, 0.04 * cand_verified_count)
        if not reasons:
            reasons.append(f"{cand_verified_count} verified skills on passport")

    if mutual_count > 0:
        score += min(0.12, 0.04 * mutual_count)
        reasons.append(f"{mutual_count} mutual connection{'s' if mutual_count > 1 else ''}")

    vec_sim = _cosine_similarity(viewer_vec, cand_vec)
    if vec_sim > 0.65:
        score += 0.15 * vec_sim

    if viewer_categories and cand_categories and len(viewer_categories ^ cand_categories) >= 1 and (viewer_categories & cand_categories):
        score += 0.05

    if not reasons:
        reasons.append("Active student builder on Lumina Intel")

    return round(min(score, 0.99), 3), reasons[:3]


async def _serialize_network_user(
    student: Student,
    *,
    skills: list[str],
    verified_count: int,
    mutual_count: int,
    reasons: list[str],
    match_score: float,
    conn_status_tuple: tuple[str, uuid.UUID] | None,
    following_ids: set[uuid.UUID],
    follower_ids: set[uuid.UUID],
    online_map: dict[uuid.UUID, bool],
    prefs_map: dict[uuid.UUID, SocialPrivacyPreference],
) -> SocialNetworkUserOut:
    _, _, target_roles, headline = _extract_career_sets(student)
    prefs = prefs_map.get(student.id)
    show_online = prefs.show_activity_status if prefs else True
    return SocialNetworkUserOut(
        id=student.id,
        full_name=student.full_name,
        profile_picture_url=student.profile_picture_url,
        university=student.university,
        graduation_year=student.graduation_year,
        headline=headline,
        target_roles=target_roles,
        top_skills=skills[:6],
        verified_skills_count=verified_count,
        mutual_connections_count=mutual_count,
        recommendation_reasons=reasons,
        match_score=match_score,
        connection_status=(conn_status_tuple[0] if conn_status_tuple else "none"),  # type: ignore[arg-type]
        connection_id=(conn_status_tuple[1] if conn_status_tuple else None),
        is_following=student.id in following_ids,
        is_follower=student.id in follower_ids,
        is_online=bool(show_online and online_map.get(student.id, False)),
    )


async def get_network_overview(
    session: AsyncSession,
    viewer: Student,
    *,
    query: str | None = None,
) -> SocialNetworkOverviewOut:
    _, _, blocked_ids = await get_blocked_user_ids(session, viewer.id)
    status_map, following_ids, follower_ids, adj = await _load_relationships_map(
        session, viewer.id
    )
    viewer_connections = adj.get(viewer.id, set())

    all_students = (
        await session.scalars(select(Student).order_by(Student.created_at.desc()))
    ).all()
    all_ids = [s.id for s in all_students]
    prefs_rows = (
        await session.scalars(
            select(SocialPrivacyPreference).where(
                SocialPrivacyPreference.student_id.in_(all_ids)
            )
        )
    ).all()
    prefs_map = {p.student_id: p for p in prefs_rows}

    names_map, verified_map, cats_map, vec_map = await _load_student_skill_profiles(
        session, all_ids
    )
    online_map = await realtime_hub.batch_online_status(all_ids)

    viewer_skills = names_map.get(viewer.id, [])
    viewer_cats = cats_map.get(viewer.id, set())
    viewer_vec = vec_map.get(viewer.id)

    search_term = (query or "").strip().lower()
    student_by_id = {s.id: s for s in all_students}

    def matches_search(student: Student) -> bool:
        if not search_term:
            return True
        skills_text = " ".join(names_map.get(student.id, [])).lower()
        roles, interests, _, headline = _extract_career_sets(student)
        haystack = " ".join(
            [
                student.full_name.lower(),
                (student.university or "").lower(),
                (headline or "").lower(),
                skills_text,
                " ".join(roles),
                " ".join(interests),
            ]
        )
        return search_term in haystack

    suggested_scored: list[tuple[float, SocialNetworkUserOut]] = []
    connections_list: list[SocialNetworkUserOut] = []
    followers_list: list[SocialNetworkUserOut] = []
    following_list: list[SocialNetworkUserOut] = []

    for cand in all_students:
        if cand.id == viewer.id or cand.id in blocked_ids:
            continue
        if not matches_search(cand):
            continue
        cand_prefs = prefs_map.get(cand.id)
        discoverable = cand_prefs.discoverable if cand_prefs else True
        mutual_count = len(viewer_connections & adj.get(cand.id, set()))
        score, reasons = _compute_recommendation(
            viewer,
            viewer_skills,
            viewer_cats,
            viewer_vec,
            cand,
            names_map.get(cand.id, []),
            cats_map.get(cand.id, set()),
            vec_map.get(cand.id),
            verified_map.get(cand.id, 0),
            mutual_count,
        )
        user_out = await _serialize_network_user(
            cand,
            skills=names_map.get(cand.id, []),
            verified_count=verified_map.get(cand.id, 0),
            mutual_count=mutual_count,
            reasons=reasons,
            match_score=score,
            conn_status_tuple=status_map.get(cand.id),
            following_ids=following_ids,
            follower_ids=follower_ids,
            online_map=online_map,
            prefs_map=prefs_map,
        )
        conn_st = status_map.get(cand.id, ("none", None))[0]
        if conn_st == "connected":
            connections_list.append(user_out)
        elif conn_st == "none" and discoverable:
            suggested_scored.append((score, user_out))

        if cand.id in follower_ids:
            followers_list.append(user_out)
        if cand.id in following_ids:
            following_list.append(user_out)

    suggested_scored.sort(key=lambda pair: pair[0], reverse=True)
    suggested_list = [item for _, item in suggested_scored[:25]]

    # Build received and sent connection requests
    pending_conns = (
        await session.scalars(
            select(SocialConnection)
            .where(
                and_(
                    SocialConnection.status == "pending",
                    or_(
                        SocialConnection.requester_id == viewer.id,
                        SocialConnection.recipient_id == viewer.id,
                    ),
                )
            )
            .order_by(SocialConnection.created_at.desc())
        )
    ).all()

    received_requests: list[SocialConnectionRequestOut] = []
    sent_requests: list[SocialConnectionRequestOut] = []

    async def _quick_user(uid: uuid.UUID) -> SocialNetworkUserOut:
        st = student_by_id[uid]
        mutual = len(viewer_connections & adj.get(uid, set()))
        return await _serialize_network_user(
            st,
            skills=names_map.get(uid, []),
            verified_count=verified_map.get(uid, 0),
            mutual_count=mutual,
            reasons=[],
            match_score=0.0,
            conn_status_tuple=status_map.get(uid),
            following_ids=following_ids,
            follower_ids=follower_ids,
            online_map=online_map,
            prefs_map=prefs_map,
        )

    for conn in pending_conns:
        if conn.requester_id in blocked_ids or conn.recipient_id in blocked_ids:
            continue
        if (
            conn.requester_id not in student_by_id
            or conn.recipient_id not in student_by_id
        ):
            continue
        req_out = SocialConnectionRequestOut(
            id=conn.id,
            requester=await _quick_user(conn.requester_id),
            recipient=await _quick_user(conn.recipient_id),
            status=conn.status,
            message=conn.message,
            created_at=conn.created_at,
        )
        if conn.recipient_id == viewer.id:
            received_requests.append(req_out)
        else:
            sent_requests.append(req_out)

    return SocialNetworkOverviewOut(
        suggested=suggested_list,
        connections=connections_list,
        received_requests=received_requests,
        sent_requests=sent_requests,
        followers=followers_list,
        following=following_list,
    )


async def send_connection_request(
    session: AsyncSession,
    requester: Student,
    recipient_id: uuid.UUID,
    message: str | None,
) -> SocialConnectionRequestOut:
    if requester.id == recipient_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot connect with yourself.")
    recipient = await session.get(Student, recipient_id)
    if recipient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found.")
    if await is_blocked_between(session, requester.id, recipient_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cannot connect with this user.")

    recipient_prefs = await get_or_create_privacy_preferences(session, recipient_id)
    policy = recipient_prefs.connection_request_policy
    if policy == "nobody":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "This user is not accepting new connection requests.",
        )
    if policy == "same_institution":
        if not (
            requester.university
            and recipient.university
            and requester.university.strip().lower()
            == recipient.university.strip().lower()
        ):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "This user only accepts connection requests from their institution.",
            )
    if policy == "mutual_connections":
        _, _, _, adj = await _load_relationships_map(session, requester.id)
        if not (adj.get(requester.id, set()) & adj.get(recipient_id, set())):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "This user requires at least one mutual connection.",
            )

    existing = await session.scalar(
        select(SocialConnection).where(
            and_(
                SocialConnection.status.in_(["pending", "accepted"]),
                or_(
                    and_(
                        SocialConnection.requester_id == requester.id,
                        SocialConnection.recipient_id == recipient_id,
                    ),
                    and_(
                        SocialConnection.requester_id == recipient_id,
                        SocialConnection.recipient_id == requester.id,
                    ),
                ),
            )
        )
    )
    if existing is not None:
        if existing.status == "accepted":
            raise HTTPException(status.HTTP_409_CONFLICT, "Already connected.")
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A pending connection request already exists."
        )

    conn = SocialConnection(
        requester_id=requester.id,
        recipient_id=recipient_id,
        status="pending",
        message=message,
    )
    session.add(conn)
    await session.flush()

    await create_social_notification(
        session,
        recipient_id=recipient_id,
        actor_id=requester.id,
        notification_type="connection_request",
        title="New connection request",
        body=f"{requester.full_name} wants to connect with you.",
        entity_type="connection",
        entity_id=conn.id,
        action_url="/social/my-network",
        dedupe_key=f"conn_req:{requester.id}:{recipient_id}",
    )

    overview = await get_network_overview(session, requester)
    for req in overview.sent_requests:
        if req.id == conn.id:
            return req
    raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to serialize request.")


async def respond_connection_request(
    session: AsyncSession,
    viewer: Student,
    connection_id: uuid.UUID,
    decision: str,
) -> None:
    conn = await session.get(SocialConnection, connection_id)
    if conn is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Connection request not found.")
    if decision in ("accept", "decline"):
        if conn.recipient_id != viewer.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the recipient can respond.")
        if conn.status != "pending":
            raise HTTPException(status.HTTP_409_CONFLICT, "Request is no longer pending.")
        conn.status = "accepted" if decision == "accept" else "declined"
        conn.updated_at = utc_now()
        if decision == "accept":
            # Auto-follow each other on connection acceptance? Keep explicit or allow natural mutual follow
            await create_social_notification(
                session,
                recipient_id=conn.requester_id,
                actor_id=viewer.id,
                notification_type="connection_accepted",
                title="Connection request accepted",
                body=f"{viewer.full_name} accepted your connection request.",
                entity_type="connection",
                entity_id=conn.id,
                action_url="/social/my-network",
                dedupe_key=f"conn_acc:{conn.id}",
            )
    elif decision == "cancel":
        if conn.requester_id != viewer.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the requester can cancel.")
        if conn.status != "pending":
            raise HTTPException(status.HTTP_409_CONFLICT, "Request is no longer pending.")
        conn.status = "cancelled"
        conn.updated_at = utc_now()
    elif decision == "remove":
        if viewer.id not in (conn.requester_id, conn.recipient_id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not authorized.")
        await session.delete(conn)
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unsupported connection action.")
    await session.flush()


async def remove_connection_by_user(
    session: AsyncSession, viewer_id: uuid.UUID, target_user_id: uuid.UUID
) -> None:
    conn = await session.scalar(
        select(SocialConnection).where(
            and_(
                SocialConnection.status == "accepted",
                or_(
                    and_(
                        SocialConnection.requester_id == viewer_id,
                        SocialConnection.recipient_id == target_user_id,
                    ),
                    and_(
                        SocialConnection.requester_id == target_user_id,
                        SocialConnection.recipient_id == viewer_id,
                    ),
                ),
            )
        )
    )
    if conn is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Connection not found.")
    await session.delete(conn)
    await session.flush()


async def toggle_follow(
    session: AsyncSession, follower_id: uuid.UUID, target_id: uuid.UUID
) -> bool:
    if follower_id == target_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot follow yourself.")
    target = await session.get(Student, target_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found.")
    if await is_blocked_between(session, follower_id, target_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cannot follow this user.")

    existing = await session.scalar(
        select(SocialFollow).where(
            and_(
                SocialFollow.follower_id == follower_id,
                SocialFollow.following_id == target_id,
            )
        )
    )
    if existing is not None:
        await session.delete(existing)
        await session.flush()
        return False

    session.add(SocialFollow(follower_id=follower_id, following_id=target_id))
    await session.flush()
    return True


async def get_public_profile(
    session: AsyncSession,
    viewer: Student,
    target_id: uuid.UUID,
    recent_posts: list[SocialPostOut],
) -> SocialPublicProfileOut:
    target = await session.get(Student, target_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found.")
    is_blocked = await is_blocked_between(session, viewer.id, target_id)
    if is_blocked:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile unavailable.")

    target_prefs = await get_or_create_privacy_preferences(session, target_id)
    status_map, following_ids, _, adj = await _load_relationships_map(session, viewer.id)
    conn_tuple = status_map.get(target_id)
    is_connected = bool(conn_tuple and conn_tuple[0] == "connected")
    mutual_count = len(adj.get(viewer.id, set()) & adj.get(target_id, set()))

    allowed = can_view_full_profile(
        viewer_id=viewer.id,
        viewer_university=viewer.university,
        target_student=target,
        target_visibility=target_prefs.profile_visibility,
        is_connected=is_connected,
        is_blocked=False,
    )
    _, _, _, headline = _extract_career_sets(target)
    online_map = await realtime_hub.batch_online_status([target_id])
    is_online = bool(
        target_prefs.show_activity_status and online_map.get(target_id, False)
    )

    can_msg = target_prefs.message_policy != "nobody" and (
        target_prefs.message_policy != "connections_only" or is_connected
    )

    if not allowed:
        msg = (
            "This user restricts full profile details to connections."
            if target_prefs.profile_visibility == "connections"
            else "This user's profile details are private."
        )
        return SocialPublicProfileOut(
            id=target.id,
            full_name=target.full_name,
            profile_picture_url=target.profile_picture_url,
            profile_visibility=target_prefs.profile_visibility,  # type: ignore[arg-type]
            university=target.university if target_prefs.profile_visibility != "private" else None,
            headline=headline if target_prefs.profile_visibility != "private" else None,
            mutual_connections_count=mutual_count,
            connection_status="self"
            if viewer.id == target_id
            else (conn_tuple[0] if conn_tuple else "none"),  # type: ignore[arg-type]
            connection_id=conn_tuple[1] if conn_tuple else None,
            is_following=target_id in following_ids,
            is_online=is_online,
            can_message=can_msg,
            restricted_notice=msg,
        )

    skill_rows = (
        await session.execute(
            select(StudentSkill, Skill)
            .join(Skill, Skill.id == StudentSkill.skill_id)
            .where(StudentSkill.student_id == target_id)
        )
    ).all()
    dedup_skills: dict[str, dict[str, Any]] = {}
    for st_skill, sk in skill_rows:
        tier_val = (
            st_skill.verification_tier.value
            if hasattr(st_skill.verification_tier, "value")
            else str(st_skill.verification_tier)
        )
        existing_entry = dedup_skills.get(sk.canonical_name)
        if existing_entry is None or tier_val == "verified":
            dedup_skills[sk.canonical_name] = {
                "skill_name": sk.canonical_name,
                "category": sk.category,
                "verification_tier": tier_val,
                "confidence": float(st_skill.extraction_confidence),
            }

    achievements_rows = (
        await session.scalars(
            select(StudentAchievement)
            .where(StudentAchievement.student_id == target_id)
            .order_by(StudentAchievement.issue_date.desc())
            .limit(8)
        )
    ).all()
    achievements = [
        {
            "id": str(ach.id),
            "title": ach.title,
            "achievement_type": ach.achievement_type,
            "issuer_organization": ach.issuer_organization,
            "verification_status": ach.verification_status,
            "issue_date": ach.issue_date.isoformat(),
        }
        for ach in achievements_rows
    ]

    return SocialPublicProfileOut(
        id=target.id,
        full_name=target.full_name,
        profile_picture_url=target.profile_picture_url,
        profile_visibility=target_prefs.profile_visibility,  # type: ignore[arg-type]
        university=target.university,
        graduation_year=target.graduation_year,
        headline=headline,
        career_goals=target.career_goals,
        verified_skills=list(dedup_skills.values())[:12],
        achievements=achievements,
        recent_posts=recent_posts,
        mutual_connections_count=mutual_count,
        connection_status="self"
        if viewer.id == target_id
        else (conn_tuple[0] if conn_tuple else "none"),  # type: ignore[arg-type]
        connection_id=conn_tuple[1] if conn_tuple else None,
        is_following=target_id in following_ids,
        is_online=is_online,
        can_message=can_msg,
    )
