from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import and_, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.domain import AuditLog, Student
from app.models.social import (
    SocialBlock,
    SocialConnection,
    SocialConversation,
    SocialFollow,
    SocialPost,
    SocialPrivacyPreference,
    SocialReport,
)
from app.schemas.social import (
    SocialBlockedUserOut,
    SocialPrivacyPreferencesOut,
    SocialPrivacyPreferencesUpdate,
    SocialReportCreate,
)

DEFAULT_NOTIFICATION_PREFS = {
    "connections": True,
    "messages": True,
    "posts": True,
    "collaborations": True,
    "skill_exchange": True,
}


def utc_now() -> datetime:
    return datetime.now(UTC)


async def get_or_create_privacy_preferences(
    session: AsyncSession, student_id: uuid.UUID
) -> SocialPrivacyPreference:
    prefs = await session.scalar(
        select(SocialPrivacyPreference).where(
            SocialPrivacyPreference.student_id == student_id
        )
    )
    if prefs is not None:
        return prefs
    prefs = SocialPrivacyPreference(
        student_id=student_id,
        avatar_visibility="private",
        notification_preferences=dict(DEFAULT_NOTIFICATION_PREFS),
    )
    session.add(prefs)
    await session.flush()
    return prefs


def serialize_privacy_preferences(
    prefs: SocialPrivacyPreference,
) -> SocialPrivacyPreferencesOut:
    merged_notif = dict(DEFAULT_NOTIFICATION_PREFS)
    if isinstance(prefs.notification_preferences, dict):
        for key, value in prefs.notification_preferences.items():
            merged_notif[str(key)] = bool(value)
    return SocialPrivacyPreferencesOut(
        student_id=prefs.student_id,
        profile_visibility=prefs.profile_visibility,  # type: ignore[arg-type]
        avatar_visibility=prefs.avatar_visibility,  # type: ignore[arg-type]
        default_post_visibility=prefs.default_post_visibility,  # type: ignore[arg-type]
        connection_request_policy=prefs.connection_request_policy,  # type: ignore[arg-type]
        message_policy=prefs.message_policy,  # type: ignore[arg-type]
        show_activity_status=prefs.show_activity_status,
        show_read_receipts=prefs.show_read_receipts,
        discoverable=prefs.discoverable,
        notification_preferences=merged_notif,
        updated_at=prefs.updated_at,
    )


async def update_privacy_preferences(
    session: AsyncSession,
    student_id: uuid.UUID,
    payload: SocialPrivacyPreferencesUpdate,
) -> SocialPrivacyPreferencesOut:
    prefs = await get_or_create_privacy_preferences(session, student_id)
    if payload.profile_visibility is not None:
        prefs.profile_visibility = payload.profile_visibility
    if payload.avatar_visibility is not None:
        prefs.avatar_visibility = payload.avatar_visibility
    if payload.default_post_visibility is not None:
        prefs.default_post_visibility = payload.default_post_visibility
    if payload.connection_request_policy is not None:
        prefs.connection_request_policy = payload.connection_request_policy
    if payload.message_policy is not None:
        prefs.message_policy = payload.message_policy
    if payload.show_activity_status is not None:
        prefs.show_activity_status = payload.show_activity_status
    if payload.show_read_receipts is not None:
        prefs.show_read_receipts = payload.show_read_receipts
    if payload.discoverable is not None:
        prefs.discoverable = payload.discoverable
    if payload.notification_preferences is not None:
        merged = dict(DEFAULT_NOTIFICATION_PREFS)
        if isinstance(prefs.notification_preferences, dict):
            merged.update({str(k): bool(v) for k, v in prefs.notification_preferences.items()})
        for key, value in payload.notification_preferences.items():
            if key in DEFAULT_NOTIFICATION_PREFS:
                merged[key] = bool(value)
        prefs.notification_preferences = merged
    prefs.updated_at = utc_now()
    session.add(
        AuditLog(
            actor_id=student_id,
            action="social.privacy.updated",
            entity_type="social_privacy_preferences",
            entity_id=student_id,
            details={
                "profile_visibility": prefs.profile_visibility,
                "avatar_visibility": prefs.avatar_visibility,
                "default_post_visibility": prefs.default_post_visibility,
                "discoverable": prefs.discoverable,
            },
        )
    )
    await session.flush()
    return serialize_privacy_preferences(prefs)


async def get_blocked_user_ids(
    session: AsyncSession, user_id: uuid.UUID
) -> tuple[set[uuid.UUID], set[uuid.UUID], set[uuid.UUID]]:
    rows = (
        await session.scalars(
            select(SocialBlock).where(
                or_(
                    SocialBlock.blocker_id == user_id,
                    SocialBlock.blocked_id == user_id,
                )
            )
        )
    ).all()
    blocked_by_me: set[uuid.UUID] = set()
    blocked_me: set[uuid.UUID] = set()
    for row in rows:
        if row.blocker_id == user_id:
            blocked_by_me.add(row.blocked_id)
        else:
            blocked_me.add(row.blocker_id)
    return blocked_by_me, blocked_me, blocked_by_me | blocked_me


async def is_blocked_between(
    session: AsyncSession, user_a_id: uuid.UUID, user_b_id: uuid.UUID
) -> bool:
    if user_a_id == user_b_id:
        return False
    row = await session.scalar(
        select(SocialBlock.id).where(
            or_(
                and_(
                    SocialBlock.blocker_id == user_a_id,
                    SocialBlock.blocked_id == user_b_id,
                ),
                and_(
                    SocialBlock.blocker_id == user_b_id,
                    SocialBlock.blocked_id == user_a_id,
                ),
            )
        )
    )
    return row is not None


async def block_user(
    session: AsyncSession, blocker_id: uuid.UUID, target_id: uuid.UUID
) -> None:
    if blocker_id == target_id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "You cannot block yourself."
        )
    target = await session.get(Student, target_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")

    existing = await session.scalar(
        select(SocialBlock).where(
            and_(
                SocialBlock.blocker_id == blocker_id,
                SocialBlock.blocked_id == target_id,
            )
        )
    )
    if existing is None:
        session.add(SocialBlock(blocker_id=blocker_id, blocked_id=target_id))

    # Remove follow relationships in both directions
    await session.execute(
        delete(SocialFollow).where(
            or_(
                and_(
                    SocialFollow.follower_id == blocker_id,
                    SocialFollow.following_id == target_id,
                ),
                and_(
                    SocialFollow.follower_id == target_id,
                    SocialFollow.following_id == blocker_id,
                ),
            )
        )
    )

    # Terminate any active or pending connection between the two users
    conns = (
        await session.scalars(
            select(SocialConnection).where(
                or_(
                    and_(
                        SocialConnection.requester_id == blocker_id,
                        SocialConnection.recipient_id == target_id,
                    ),
                    and_(
                        SocialConnection.requester_id == target_id,
                        SocialConnection.recipient_id == blocker_id,
                    ),
                )
            )
        )
    ).all()
    for conn in conns:
        await session.delete(conn)

    # Decline any pending message request conversation without notifying the blocked user
    u_a, u_b = sorted((blocker_id, target_id), key=lambda value: str(value))
    conv = await session.scalar(
        select(SocialConversation).where(
            and_(
                SocialConversation.user_a_id == u_a,
                SocialConversation.user_b_id == u_b,
            )
        )
    )
    if conv is not None and conv.request_status == "pending":
        conv.request_status = "declined"
        conv.updated_at = utc_now()

    session.add(
        AuditLog(
            actor_id=blocker_id,
            action="social.user.blocked",
            entity_type="student",
            entity_id=target_id,
            details={"blocker_id": str(blocker_id)},
        )
    )
    await session.flush()


async def unblock_user(
    session: AsyncSession, blocker_id: uuid.UUID, target_id: uuid.UUID
) -> None:
    existing = await session.scalar(
        select(SocialBlock).where(
            and_(
                SocialBlock.blocker_id == blocker_id,
                SocialBlock.blocked_id == target_id,
            )
        )
    )
    if existing is None:
        return
    await session.delete(existing)
    session.add(
        AuditLog(
            actor_id=blocker_id,
            action="social.user.unblocked",
            entity_type="student",
            entity_id=target_id,
            details={"blocker_id": str(blocker_id)},
        )
    )
    await session.flush()


async def list_blocked_users(
    session: AsyncSession, blocker_id: uuid.UUID
) -> list[SocialBlockedUserOut]:
    rows = (
        await session.execute(
            select(SocialBlock, Student)
            .join(Student, Student.id == SocialBlock.blocked_id)
            .where(SocialBlock.blocker_id == blocker_id)
            .order_by(SocialBlock.created_at.desc())
        )
    ).all()
    return [
        SocialBlockedUserOut(
            student_id=student.id,
            full_name=student.full_name,
            university=student.university,
            profile_picture_url=student.profile_picture_url,
            blocked_at=block.created_at,
        )
        for block, student in rows
    ]


async def get_connected_user_ids(
    session: AsyncSession, user_id: uuid.UUID
) -> set[uuid.UUID]:
    rows = (
        await session.scalars(
            select(SocialConnection).where(
                and_(
                    SocialConnection.status == "accepted",
                    or_(
                        SocialConnection.requester_id == user_id,
                        SocialConnection.recipient_id == user_id,
                    ),
                )
            )
        )
    ).all()
    connected: set[uuid.UUID] = set()
    for row in rows:
        connected.add(
            row.recipient_id if row.requester_id == user_id else row.requester_id
        )
    return connected


def can_view_post_visibility(
    *,
    viewer_id: uuid.UUID,
    viewer_university: str | None,
    post: SocialPost,
    author_university: str | None,
    connected_ids: set[uuid.UUID],
    blocked_ids: set[uuid.UUID],
) -> bool:
    if post.is_deleted:
        return False
    if post.author_id == viewer_id:
        return True
    if post.is_draft:
        return False
    if post.author_id in blocked_ids:
        return False
    if post.visibility == "private":
        return False
    if post.visibility == "connections":
        return post.author_id in connected_ids
    if post.visibility == "institution":
        return bool(
            viewer_university
            and author_university
            and viewer_university.strip().lower() == author_university.strip().lower()
        )
    return True


def can_view_full_profile(
    *,
    viewer_id: uuid.UUID,
    viewer_university: str | None,
    target_student: Student,
    target_visibility: str,
    is_connected: bool,
    is_blocked: bool,
) -> bool:
    if is_blocked:
        return False
    if target_student.id == viewer_id:
        return True
    if target_visibility == "private":
        return False
    if target_visibility == "connections":
        return is_connected
    if target_visibility == "institution":
        return bool(
            viewer_university
            and target_student.university
            and viewer_university.strip().lower()
            == target_student.university.strip().lower()
        )
    return True

async def can_view_student_avatar(
    session: AsyncSession,
    *,
    viewer: Student,
    target: Student,
) -> bool:
    """Require both profile and avatar visibility permission."""

    if viewer.id == target.id:
        return True

    if await is_blocked_between(
        session, viewer.id, target.id
    ):
        return False

    prefs = await session.scalar(
        select(SocialPrivacyPreference).where(
            SocialPrivacyPreference.student_id == target.id
        )
    )

    if prefs is None:
        return False

    allowed_scopes = {"public", "connections"}

    if (
        prefs.profile_visibility not in allowed_scopes
        or prefs.avatar_visibility not in allowed_scopes
    ):
        return False

    if (
        prefs.profile_visibility == "connections"
        or prefs.avatar_visibility == "connections"
    ):
        connected_ids = await get_connected_user_ids(
            session, viewer.id
        )
        return target.id in connected_ids

    return True


async def create_report(
    session: AsyncSession,
    reporter_id: uuid.UUID,
    payload: SocialReportCreate,
) -> uuid.UUID:
    report = SocialReport(
        reporter_id=reporter_id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason,
        details=payload.details,
        status="open",
    )
    session.add(report)
    await session.flush()
    session.add(
        AuditLog(
            actor_id=reporter_id,
            action="social.report.created",
            entity_type=payload.target_type,
            entity_id=payload.target_id,
            details={"report_id": str(report.id), "reason": payload.reason},
        )
    )
    await session.flush()
    return report.id
