from __future__ import annotations

import uuid

from sqlalchemy import and_, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.domain import Student
from app.models.social import SocialNotification, SocialPrivacyPreference
from app.schemas.social import (
    SocialAuthorSummary,
    SocialNotificationOut,
    SocialNotificationsListOut,
)
from app.services.social_privacy_service import (
    DEFAULT_NOTIFICATION_PREFS,
    is_blocked_between,
)
from app.services.social_realtime import realtime_hub

NOTIFICATION_CATEGORY_MAP = {
    "connection_request": "connections",
    "connection_accepted": "connections",
    "new_message": "messages",
    "message_request": "messages",
    "post_reaction": "posts",
    "post_comment": "posts",
    "comment_reply": "posts",
    "mention": "posts",
    "collaboration_request": "collaborations",
    "collaboration_decision": "collaborations",
    "skill_exchange_request": "skill_exchange",
    "skill_exchange_decision": "skill_exchange",
}


async def _author_summary(
    session: AsyncSession, actor_id: uuid.UUID | None
) -> SocialAuthorSummary | None:
    if actor_id is None:
        return None
    student = await session.get(Student, actor_id)
    if student is None:
        return None
    return SocialAuthorSummary(
        id=student.id,
        full_name=student.full_name,
        profile_picture_url=student.profile_picture_url,
        university=student.university,
        graduation_year=student.graduation_year,
    )


async def create_social_notification(
    session: AsyncSession,
    *,
    recipient_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    notification_type: str,
    title: str,
    body: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    action_url: str | None = None,
    dedupe_key: str | None = None,
) -> SocialNotification | None:
    if actor_id is not None and actor_id == recipient_id:
        return None
    if actor_id is not None and await is_blocked_between(session, recipient_id, actor_id):
        return None

    prefs = await session.scalar(
        select(SocialPrivacyPreference).where(
            SocialPrivacyPreference.student_id == recipient_id
        )
    )
    if prefs is not None and isinstance(prefs.notification_preferences, dict):
        pref_bucket = NOTIFICATION_CATEGORY_MAP.get(notification_type)
        if pref_bucket:
            enabled = prefs.notification_preferences.get(
                pref_bucket, DEFAULT_NOTIFICATION_PREFS.get(pref_bucket, True)
            )
            if not enabled:
                return None

    if dedupe_key:
        existing_unread = await session.scalar(
            select(SocialNotification).where(
                and_(
                    SocialNotification.recipient_id == recipient_id,
                    SocialNotification.dedupe_key == dedupe_key,
                    SocialNotification.is_read.is_(False),
                )
            )
        )
        if existing_unread is not None:
            return existing_unread

    notif = SocialNotification(
        recipient_id=recipient_id,
        actor_id=actor_id,
        notification_type=notification_type,
        entity_type=entity_type,
        entity_id=entity_id,
        title=title[:200],
        body=body[:500],
        action_url=action_url,
        is_read=False,
        dedupe_key=dedupe_key,
    )
    session.add(notif)
    await session.flush()

    actor_summary = await _author_summary(session, actor_id)
    out = SocialNotificationOut(
        id=notif.id,
        actor=actor_summary,
        notification_type=notif.notification_type,
        entity_type=notif.entity_type,
        entity_id=notif.entity_id,
        title=notif.title,
        body=notif.body,
        action_url=notif.action_url,
        is_read=notif.is_read,
        created_at=notif.created_at,
    )
    await realtime_hub.publish_user_event(
        recipient_id,
        "notification.created",
        out.model_dump(mode="json"),
    )
    return notif


async def list_notifications(
    session: AsyncSession, recipient_id: uuid.UUID, *, limit: int = 40
) -> SocialNotificationsListOut:
    rows = (
        await session.scalars(
            select(SocialNotification)
            .where(SocialNotification.recipient_id == recipient_id)
            .order_by(SocialNotification.created_at.desc())
            .limit(min(max(limit, 1), 100))
        )
    ).all()
    unread_count = (
        await session.scalar(
            select(func.count(SocialNotification.id)).where(
                and_(
                    SocialNotification.recipient_id == recipient_id,
                    SocialNotification.is_read.is_(False),
                )
            )
        )
        or 0
    )

    actor_ids = {row.actor_id for row in rows if row.actor_id is not None}
    actor_map: dict[uuid.UUID, SocialAuthorSummary] = {}
    if actor_ids:
        students = (
            await session.scalars(select(Student).where(Student.id.in_(actor_ids)))
        ).all()
        for student in students:
            actor_map[student.id] = SocialAuthorSummary(
                id=student.id,
                full_name=student.full_name,
                profile_picture_url=student.profile_picture_url,
                university=student.university,
                graduation_year=student.graduation_year,
            )

    items = [
        SocialNotificationOut(
            id=row.id,
            actor=actor_map.get(row.actor_id) if row.actor_id else None,
            notification_type=row.notification_type,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            title=row.title,
            body=row.body,
            action_url=row.action_url,
            is_read=row.is_read,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return SocialNotificationsListOut(items=items, unread_count=int(unread_count))


async def mark_notification_read(
    session: AsyncSession, recipient_id: uuid.UUID, notification_id: uuid.UUID
) -> None:
    await session.execute(
        update(SocialNotification)
        .where(
            and_(
                SocialNotification.id == notification_id,
                SocialNotification.recipient_id == recipient_id,
            )
        )
        .values(is_read=True)
    )
    await session.flush()


async def mark_all_notifications_read(
    session: AsyncSession, recipient_id: uuid.UUID
) -> None:
    await session.execute(
        update(SocialNotification)
        .where(
            and_(
                SocialNotification.recipient_id == recipient_id,
                SocialNotification.is_read.is_(False),
            )
        )
        .values(is_read=True)
    )
    await session.flush()
