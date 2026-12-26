from __future__ import annotations

import base64
import uuid
from collections import defaultdict
from datetime import datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.domain import Student
from app.models.social import (
    SocialConversation,
    SocialConversationParticipantState,
    SocialMediaAttachment,
    SocialMessage,
    SocialMessageHidden,
    SocialMessageReaction,
    SocialPrivacyPreference,
)
from app.schemas.social import (
    SocialAuthorSummary,
    SocialConversationOut,
    SocialEditMessageRequest,
    SocialMessageOut,
    SocialMessageReactionSummaryOut,
    SocialMessageReplyPreviewOut,
    SocialMessagesPageOut,
    SocialSendMessageRequest,
)
from app.services.social_media_service import serialize_media_attachment
from app.services.social_notification_service import create_social_notification
from app.services.social_privacy_service import (
    get_blocked_user_ids,
    get_connected_user_ids,
    get_or_create_privacy_preferences,
    is_blocked_between,
    utc_now,
)
from app.services.social_realtime import realtime_hub


def _encode_msg_cursor(created_at: datetime, msg_id: uuid.UUID) -> str:
    raw = f"{created_at.isoformat()}|{msg_id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_msg_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    try:
        decoded = base64.urlsafe_b64decode(cursor.encode()).decode()
        ts_str, id_str = decoded.split("|", 1)
        return datetime.fromisoformat(ts_str), uuid.UUID(id_str)
    except Exception as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Invalid message cursor."
        ) from exc


async def _get_or_create_participant_state(
    session: AsyncSession, conversation_id: uuid.UUID, user_id: uuid.UUID
) -> SocialConversationParticipantState:
    st = await session.scalar(
        select(SocialConversationParticipantState).where(
            and_(
                SocialConversationParticipantState.conversation_id == conversation_id,
                SocialConversationParticipantState.user_id == user_id,
            )
        )
    )
    if st is not None:
        return st
    st = SocialConversationParticipantState(
        conversation_id=conversation_id, user_id=user_id
    )
    session.add(st)
    await session.flush()
    return st


async def _hydrate_messages(
    session: AsyncSession,
    viewer_id: uuid.UUID,
    peer_id: uuid.UUID,
    messages: list[SocialMessage],
    *,
    peer_last_read_at: datetime | None,
    allow_read_receipts: bool,
) -> list[SocialMessageOut]:
    if not messages:
        return []
    msg_ids = [m.id for m in messages]
    reply_ids = {m.reply_to_message_id for m in messages if m.reply_to_message_id}

    reply_map: dict[uuid.UUID, SocialMessage] = {}
    if reply_ids:
        for rm in (
            await session.scalars(
                select(SocialMessage).where(SocialMessage.id.in_(reply_ids))
            )
        ).all():
            reply_map[rm.id] = rm

    sender_ids = {m.sender_id for m in messages} | {
        rm.sender_id for rm in reply_map.values()
    }
    sender_names = {
        s.id: s.full_name
        for s in (
            await session.scalars(select(Student).where(Student.id.in_(sender_ids)))
        ).all()
    } if sender_ids else {}

    att_rows = (
        await session.scalars(
            select(SocialMediaAttachment)
            .where(SocialMediaAttachment.message_id.in_(msg_ids))
            .order_by(SocialMediaAttachment.created_at.asc())
        )
    ).all()
    att_by_msg: dict[uuid.UUID, list[SocialMediaAttachment]] = defaultdict(list)
    for att in att_rows:
        if att.message_id:
            att_by_msg[att.message_id].append(att)

    rx_rows = (
        await session.scalars(
            select(SocialMessageReaction).where(
                SocialMessageReaction.message_id.in_(msg_ids)
            )
        )
    ).all()
    rx_grouped: dict[uuid.UUID, dict[str, list[uuid.UUID]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for rx in rx_rows:
        rx_grouped[rx.message_id][rx.emoji].append(rx.user_id)

    result: list[SocialMessageOut] = []
    for m in messages:
        deleted_all = m.deleted_for_everyone_at is not None
        reply_preview: SocialMessageReplyPreviewOut | None = None
        if m.reply_to_message_id and m.reply_to_message_id in reply_map:
            rm = reply_map[m.reply_to_message_id]
            rm_deleted = rm.deleted_for_everyone_at is not None
            reply_preview = SocialMessageReplyPreviewOut(
                id=rm.id,
                sender_id=rm.sender_id,
                sender_name=sender_names.get(rm.sender_id, "Student"),
                body="Message removed" if rm_deleted else rm.body[:140],
                is_deleted=rm_deleted,
            )

        emoji_map = rx_grouped.get(m.id, {})
        reactions = [
            SocialMessageReactionSummaryOut(
                emoji=emoji,
                count=len(uids),
                reacted_by_me=viewer_id in uids,
            )
            for emoji, uids in emoji_map.items()
        ]

        read_by_recipient = False
        if (
            allow_read_receipts
            and m.sender_id == viewer_id
            and peer_last_read_at is not None
            and m.created_at <= peer_last_read_at
        ):
            read_by_recipient = True

        result.append(
            SocialMessageOut(
                id=m.id,
                conversation_id=m.conversation_id,
                sender_id=m.sender_id,
                client_message_id=m.client_message_id,
                body="This message was deleted." if deleted_all else m.body,
                reply_to=reply_preview,
                attachments=[]
                if deleted_all
                else [serialize_media_attachment(a) for a in att_by_msg.get(m.id, [])],
                reactions=[] if deleted_all else reactions,
                edited_at=m.edited_at,
                deleted_for_everyone=deleted_all,
                delivered_at=m.delivered_at,
                read_by_recipient=read_by_recipient,
                created_at=m.created_at,
            )
        )
    return result


async def _serialize_conversation(
    session: AsyncSession,
    conv: SocialConversation,
    viewer_id: uuid.UUID,
    *,
    peer_student: Student,
    peer_online: bool,
    peer_prefs: SocialPrivacyPreference | None,
    viewer_prefs: SocialPrivacyPreference | None,
) -> SocialConversationOut:
    peer_id = peer_student.id
    v_state = await _get_or_create_participant_state(session, conv.id, viewer_id)
    p_state = await _get_or_create_participant_state(session, conv.id, peer_id)

    hidden_ids = set(
        (
            await session.scalars(
                select(SocialMessageHidden.message_id).where(
                    SocialMessageHidden.user_id == viewer_id
                )
            )
        ).all()
    )
    msg_stmt = select(SocialMessage).where(SocialMessage.conversation_id == conv.id)
    if hidden_ids:
        msg_stmt = msg_stmt.where(SocialMessage.id.notin_(hidden_ids))
    latest_msg = await session.scalar(
        msg_stmt.order_by(desc(SocialMessage.created_at)).limit(1)
    )

    allow_receipts = bool(
        (viewer_prefs.show_read_receipts if viewer_prefs else True)
        and (peer_prefs.show_read_receipts if peer_prefs else True)
    )
    last_msg_out = None
    if latest_msg is not None:
        hydrated = await _hydrate_messages(
            session,
            viewer_id,
            peer_id,
            [latest_msg],
            peer_last_read_at=p_state.last_read_at,
            allow_read_receipts=allow_receipts,
        )
        last_msg_out = hydrated[0] if hydrated else None

    unread_stmt = select(func.count(SocialMessage.id)).where(
        and_(
            SocialMessage.conversation_id == conv.id,
            SocialMessage.sender_id == peer_id,
            SocialMessage.deleted_for_everyone_at.is_(None),
        )
    )
    if v_state.last_read_at is not None:
        unread_stmt = unread_stmt.where(
            SocialMessage.created_at > v_state.last_read_at
        )
    if hidden_ids:
        unread_stmt = unread_stmt.where(SocialMessage.id.notin_(hidden_ids))
    unread_count = int((await session.scalar(unread_stmt)) or 0)

    show_online = peer_prefs.show_activity_status if peer_prefs else True
    goals = peer_student.career_goals if isinstance(peer_student.career_goals, dict) else {}
    roles = goals.get("target_roles") or goals.get("targetRoles") or []
    headline = str(goals.get("headline")).strip() if goals.get("headline") else None
    if not headline and isinstance(roles, list) and roles:
        headline = f"Aspiring {roles[0]}"

    peer_summary = SocialAuthorSummary(
        id=peer_student.id,
        full_name=peer_student.full_name,
        profile_picture_url=peer_student.profile_picture_url,
        university=peer_student.university,
        graduation_year=peer_student.graduation_year,
        headline=headline,
        is_online=bool(show_online and peer_online),
    )

    return SocialConversationOut(
        id=conv.id,
        peer=peer_summary,
        request_status=conv.request_status,
        initiated_by_id=conv.initiated_by_id,
        is_request_for_me=(
            conv.request_status == "pending" and conv.initiated_by_id != viewer_id
        ),
        muted=v_state.muted,
        archived=v_state.archived,
        unread_count=unread_count,
        last_message=last_msg_out,
        last_message_at=conv.last_message_at,
        updated_at=conv.updated_at,
    )


async def start_or_get_conversation(
    session: AsyncSession, viewer: Student, recipient_id: uuid.UUID
) -> SocialConversationOut:
    if viewer.id == recipient_id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Cannot message yourself."
        )
    recipient = await session.get(Student, recipient_id)
    if recipient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Recipient not found.")
    if await is_blocked_between(session, viewer.id, recipient_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Messaging this user is blocked.")

    u_a, u_b = sorted((viewer.id, recipient_id), key=lambda x: str(x))
    conv = await session.scalar(
        select(SocialConversation).where(
            and_(
                SocialConversation.user_a_id == u_a,
                SocialConversation.user_b_id == u_b,
            )
        )
    )
    connected_ids = await get_connected_user_ids(session, viewer.id)
    is_connected = recipient_id in connected_ids
    peer_prefs = await get_or_create_privacy_preferences(session, recipient_id)
    viewer_prefs = await get_or_create_privacy_preferences(session, viewer.id)

    if conv is None:
        policy = peer_prefs.message_policy
        if policy == "nobody":
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "This user has disabled direct messages.",
            )
        if policy == "connections_only" and not is_connected:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Only connections can message this user.",
            )
        req_status = (
            "accepted"
            if (is_connected or policy == "everyone")
            else "pending"
        )
        conv = SocialConversation(
            user_a_id=u_a,
            user_b_id=u_b,
            initiated_by_id=viewer.id,
            request_status=req_status,
        )
        session.add(conv)
        await session.flush()
    elif conv.request_status == "declined":
        # Allow re-request if they later connected
        if is_connected:
            conv.request_status = "accepted"
            conv.updated_at = utc_now()
        else:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Message request was declined by this recipient.",
            )

    online_map = await realtime_hub.batch_online_status([recipient_id])
    return await _serialize_conversation(
        session,
        conv,
        viewer.id,
        peer_student=recipient,
        peer_online=online_map.get(recipient_id, False),
        peer_prefs=peer_prefs,
        viewer_prefs=viewer_prefs,
    )


async def list_conversations(
    session: AsyncSession, viewer: Student, *, include_archived: bool = False
) -> list[SocialConversationOut]:
    _, _, blocked_ids = await get_blocked_user_ids(session, viewer.id)
    convs = (
        await session.scalars(
            select(SocialConversation)
            .where(
                and_(
                    or_(
                        SocialConversation.user_a_id == viewer.id,
                        SocialConversation.user_b_id == viewer.id,
                    ),
                    SocialConversation.request_status != "declined",
                )
            )
            .order_by(
                desc(SocialConversation.last_message_at),
                desc(SocialConversation.updated_at),
            )
        )
    ).all()

    peer_ids = [
        c.user_b_id if c.user_a_id == viewer.id else c.user_a_id for c in convs
    ]
    filtered_convs = [
        c
        for c in convs
        if (c.user_b_id if c.user_a_id == viewer.id else c.user_a_id)
        not in blocked_ids
    ]
    active_peer_ids = [
        c.user_b_id if c.user_a_id == viewer.id else c.user_a_id
        for c in filtered_convs
    ]
    if not active_peer_ids:
        return []

    peers_map = {
        s.id: s
        for s in (
            await session.scalars(select(Student).where(Student.id.in_(active_peer_ids)))
        ).all()
    }
    prefs_map = {
        p.student_id: p
        for p in (
            await session.scalars(
                select(SocialPrivacyPreference).where(
                    SocialPrivacyPreference.student_id.in_(
                        list(set(active_peer_ids) | {viewer.id})
                    )
                )
            )
        ).all()
    }
    online_map = await realtime_hub.batch_online_status(active_peer_ids)
    viewer_prefs = prefs_map.get(viewer.id)

    results: list[SocialConversationOut] = []
    for conv in filtered_convs:
        pid = conv.user_b_id if conv.user_a_id == viewer.id else conv.user_a_id
        peer_st = peers_map.get(pid)
        if peer_st is None:
            continue
        item = await _serialize_conversation(
            session,
            conv,
            viewer.id,
            peer_student=peer_st,
            peer_online=online_map.get(pid, False),
            peer_prefs=prefs_map.get(pid),
            viewer_prefs=viewer_prefs,
        )
        if not include_archived and item.archived:
            continue
        results.append(item)
    return results


async def _get_authorized_conversation(
    session: AsyncSession, viewer_id: uuid.UUID, conversation_id: uuid.UUID
) -> tuple[SocialConversation, uuid.UUID]:
    conv = await session.get(SocialConversation, conversation_id)
    if conv is None or viewer_id not in (conv.user_a_id, conv.user_b_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    peer_id = conv.user_b_id if conv.user_a_id == viewer_id else conv.user_a_id
    if await is_blocked_between(session, viewer_id, peer_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Conversation is blocked.")
    return conv, peer_id


async def get_conversation_messages(
    session: AsyncSession,
    viewer: Student,
    conversation_id: uuid.UUID,
    *,
    cursor: str | None = None,
    limit: int = 40,
) -> SocialMessagesPageOut:
    limit = min(max(limit, 1), 100)
    conv, peer_id = await _get_authorized_conversation(
        session, viewer.id, conversation_id
    )
    peer = await session.get(Student, peer_id)
    if peer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Peer user not found.")

    hidden_ids = set(
        (
            await session.scalars(
                select(SocialMessageHidden.message_id).where(
                    SocialMessageHidden.user_id == viewer.id
                )
            )
        ).all()
    )

    stmt = select(SocialMessage).where(SocialMessage.conversation_id == conv.id)
    if hidden_ids:
        stmt = stmt.where(SocialMessage.id.notin_(hidden_ids))
    decoded = _decode_msg_cursor(cursor)
    if decoded:
        cur_ts, cur_id = decoded
        stmt = stmt.where(
            or_(
                SocialMessage.created_at < cur_ts,
                and_(SocialMessage.created_at == cur_ts, SocialMessage.id < cur_id),
            )
        )
    rows_desc = list(
        (
            await session.scalars(
                stmt.order_by(desc(SocialMessage.created_at), desc(SocialMessage.id)).limit(
                    limit + 1
                )
            )
        ).all()
    )
    has_more = len(rows_desc) > limit
    page_desc = rows_desc[:limit]
    next_cursor = (
        _encode_msg_cursor(page_desc[-1].created_at, page_desc[-1].id)
        if has_more and page_desc
        else None
    )
    page_asc = list(reversed(page_desc))

    # Mark delivered on fetch for incoming messages
    now = utc_now()
    for msg in page_asc:
        if msg.sender_id == peer_id and msg.delivered_at is None:
            msg.delivered_at = now

    p_state = await _get_or_create_participant_state(session, conv.id, peer_id)
    peer_prefs = await get_or_create_privacy_preferences(session, peer_id)
    viewer_prefs = await get_or_create_privacy_preferences(session, viewer.id)
    allow_receipts = bool(viewer_prefs.show_read_receipts and peer_prefs.show_read_receipts)

    hydrated = await _hydrate_messages(
        session,
        viewer.id,
        peer_id,
        page_asc,
        peer_last_read_at=p_state.last_read_at,
        allow_read_receipts=allow_receipts,
    )

    online_map = await realtime_hub.batch_online_status([peer_id])
    conv_out = await _serialize_conversation(
        session,
        conv,
        viewer.id,
        peer_student=peer,
        peer_online=online_map.get(peer_id, False),
        peer_prefs=peer_prefs,
        viewer_prefs=viewer_prefs,
    )
    await session.flush()
    return SocialMessagesPageOut(
        conversation=conv_out,
        messages=hydrated,
        next_cursor=next_cursor,
        has_more=has_more,
    )


async def send_message(
    session: AsyncSession,
    sender: Student,
    conversation_id: uuid.UUID,
    payload: SocialSendMessageRequest,
) -> SocialMessageOut:
    conv, peer_id = await _get_authorized_conversation(
        session, sender.id, conversation_id
    )
    if conv.request_status == "declined":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "This message request was declined."
        )
    if not payload.body and not payload.attachment_ids:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Message must include text or an attachment."
        )

    if payload.client_message_id:
        existing = await session.scalar(
            select(SocialMessage).where(
                and_(
                    SocialMessage.conversation_id == conv.id,
                    SocialMessage.sender_id == sender.id,
                    SocialMessage.client_message_id == payload.client_message_id,
                )
            )
        )
        if existing is not None:
            p_state = await _get_or_create_participant_state(session, conv.id, peer_id)
            hydrated_existing = await _hydrate_messages(
                session,
                sender.id,
                peer_id,
                [existing],
                peer_last_read_at=p_state.last_read_at,
                allow_read_receipts=True,
            )
            return hydrated_existing[0]

    if payload.reply_to_message_id is not None:
        reply_target = await session.get(SocialMessage, payload.reply_to_message_id)
        if reply_target is None or reply_target.conversation_id != conv.id:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "Reply target message not found."
            )

    attachments: list[SocialMediaAttachment] = []
    if payload.attachment_ids:
        attachments = list(
            (
                await session.scalars(
                    select(SocialMediaAttachment).where(
                        and_(
                            SocialMediaAttachment.id.in_(payload.attachment_ids),
                            SocialMediaAttachment.uploader_id == sender.id,
                        )
                    )
                )
            ).all()
        )
        if len(attachments) != len(set(payload.attachment_ids)):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Attachments must belong to the sender."
            )

    now = utc_now()
    peer_online_map = await realtime_hub.batch_online_status([peer_id])
    delivered_at = now if peer_online_map.get(peer_id, False) else now

    msg = SocialMessage(
        conversation_id=conv.id,
        sender_id=sender.id,
        reply_to_message_id=payload.reply_to_message_id,
        client_message_id=payload.client_message_id,
        body=payload.body,
        delivered_at=delivered_at,
    )
    session.add(msg)
    await session.flush()

    for att in attachments:
        att.message_id = msg.id

    conv.last_message_at = msg.created_at
    conv.updated_at = now
    await session.flush()

    p_state = await _get_or_create_participant_state(session, conv.id, peer_id)
    peer_prefs = await get_or_create_privacy_preferences(session, peer_id)
    sender_prefs = await get_or_create_privacy_preferences(session, sender.id)
    allow_receipts = bool(sender_prefs.show_read_receipts and peer_prefs.show_read_receipts)

    msg_out = (
        await _hydrate_messages(
            session,
            sender.id,
            peer_id,
            [msg],
            peer_last_read_at=p_state.last_read_at,
            allow_read_receipts=allow_receipts,
        )
    )[0]

    peer_view_out = (
        await _hydrate_messages(
            session,
            peer_id,
            sender.id,
            [msg],
            peer_last_read_at=None,
            allow_read_receipts=allow_receipts,
        )
    )[0]

    await realtime_hub.publish_user_event(
        peer_id,
        "message.created",
        {
            "conversation_id": str(conv.id),
            "message": peer_view_out.model_dump(mode="json"),
        },
    )
    await realtime_hub.publish_user_event(
        sender.id,
        "message.created",
        {
            "conversation_id": str(conv.id),
            "message": msg_out.model_dump(mode="json"),
        },
    )

    is_request = conv.request_status == "pending" and conv.initiated_by_id == sender.id
    await create_social_notification(
        session,
        recipient_id=peer_id,
        actor_id=sender.id,
        notification_type="message_request" if is_request else "new_message",
        title="New message request" if is_request else f"Message from {sender.full_name}",
        body=(payload.body or "Sent an attachment")[:140],
        entity_type="conversation",
        entity_id=conv.id,
        action_url=f"/social/messages?conv={conv.id}",
        dedupe_key=f"msg:{conv.id}:{sender.id}",
    )

    return msg_out


async def edit_message(
    session: AsyncSession,
    viewer: Student,
    message_id: uuid.UUID,
    payload: SocialEditMessageRequest,
) -> SocialMessageOut:
    msg = await session.get(SocialMessage, message_id)
    if msg is None or msg.deleted_for_everyone_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")
    if msg.sender_id != viewer.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the sender can edit.")
    conv, peer_id = await _get_authorized_conversation(
        session, viewer.id, msg.conversation_id
    )
    msg.body = payload.body
    msg.edited_at = utc_now()
    await session.flush()

    p_state = await _get_or_create_participant_state(session, conv.id, peer_id)
    out = (
        await _hydrate_messages(
            session,
            viewer.id,
            peer_id,
            [msg],
            peer_last_read_at=p_state.last_read_at,
            allow_read_receipts=True,
        )
    )[0]
    await realtime_hub.publish_user_event(
        peer_id,
        "message.updated",
        {"conversation_id": str(conv.id), "message": out.model_dump(mode="json")},
    )
    return out


async def delete_message(
    session: AsyncSession,
    viewer: Student,
    message_id: uuid.UUID,
    *,
    scope: str = "self",
) -> None:
    msg = await session.get(SocialMessage, message_id)
    if msg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")
    conv, peer_id = await _get_authorized_conversation(
        session, viewer.id, msg.conversation_id
    )
    if scope == "everyone":
        if msg.sender_id != viewer.id:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Only the sender can delete for everyone.",
            )
        msg.deleted_for_everyone_at = utc_now()
        await session.flush()
        await realtime_hub.publish_user_event(
            peer_id,
            "message.deleted",
            {"conversation_id": str(conv.id), "message_id": str(msg.id)},
        )
    else:
        existing = await session.scalar(
            select(SocialMessageHidden).where(
                and_(
                    SocialMessageHidden.message_id == msg.id,
                    SocialMessageHidden.user_id == viewer.id,
                )
            )
        )
        if not existing:
            session.add(
                SocialMessageHidden(message_id=msg.id, user_id=viewer.id)
            )
            await session.flush()


async def toggle_message_reaction(
    session: AsyncSession,
    viewer: Student,
    message_id: uuid.UUID,
    emoji: str,
) -> SocialMessageOut:
    msg = await session.get(SocialMessage, message_id)
    if msg is None or msg.deleted_for_everyone_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found.")
    conv, peer_id = await _get_authorized_conversation(
        session, viewer.id, msg.conversation_id
    )
    existing = await session.scalar(
        select(SocialMessageReaction).where(
            and_(
                SocialMessageReaction.message_id == msg.id,
                SocialMessageReaction.user_id == viewer.id,
                SocialMessageReaction.emoji == emoji,
            )
        )
    )
    if existing:
        await session.delete(existing)
    else:
        session.add(
            SocialMessageReaction(
                message_id=msg.id, user_id=viewer.id, emoji=emoji
            )
        )
    await session.flush()
    p_state = await _get_or_create_participant_state(session, conv.id, peer_id)
    out = (
        await _hydrate_messages(
            session,
            viewer.id,
            peer_id,
            [msg],
            peer_last_read_at=p_state.last_read_at,
            allow_read_receipts=True,
        )
    )[0]
    await realtime_hub.publish_user_event(
        peer_id,
        "message.updated",
        {"conversation_id": str(conv.id), "message": out.model_dump(mode="json")},
    )
    return out


async def mark_conversation_read(
    session: AsyncSession,
    viewer: Student,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID | None = None,
) -> None:
    conv, peer_id = await _get_authorized_conversation(
        session, viewer.id, conversation_id
    )
    state = await _get_or_create_participant_state(session, conv.id, viewer.id)
    now = utc_now()
    state.last_read_at = now
    if message_id is not None:
        state.last_read_message_id = message_id
    await session.flush()

    viewer_prefs = await get_or_create_privacy_preferences(session, viewer.id)
    peer_prefs = await get_or_create_privacy_preferences(session, peer_id)
    if viewer_prefs.show_read_receipts and peer_prefs.show_read_receipts:
        await realtime_hub.publish_user_event(
            peer_id,
            "conversation.read",
            {
                "conversation_id": str(conv.id),
                "reader_id": str(viewer.id),
                "read_at": now.isoformat(),
            },
        )


async def decide_message_request(
    session: AsyncSession,
    viewer: Student,
    conversation_id: uuid.UUID,
    decision: str,
) -> None:
    conv, _ = await _get_authorized_conversation(
        session, viewer.id, conversation_id
    )
    if conv.initiated_by_id == viewer.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the recipient can accept or decline a request."
        )
    if conv.request_status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Conversation is not pending.")
    conv.request_status = "accepted" if decision == "accept" else "declined"
    conv.updated_at = utc_now()
    await session.flush()


async def update_conversation_settings(
    session: AsyncSession,
    viewer: Student,
    conversation_id: uuid.UUID,
    *,
    muted: bool | None = None,
    archived: bool | None = None,
) -> None:
    conv, _ = await _get_authorized_conversation(
        session, viewer.id, conversation_id
    )
    state = await _get_or_create_participant_state(session, conv.id, viewer.id)
    if muted is not None:
        state.muted = muted
    if archived is not None:
        state.archived = archived
    await session.flush()


async def emit_typing_indicator(
    session: AsyncSession,
    sender: Student,
    conversation_id: uuid.UUID,
    is_typing: bool,
) -> None:
    conv, peer_id = await _get_authorized_conversation(
        session, sender.id, conversation_id
    )
    if conv.request_status == "declined":
        return
    await realtime_hub.publish_user_event(
        peer_id,
        "typing",
        {
            "conversation_id": str(conv.id),
            "user_id": str(sender.id),
            "is_typing": bool(is_typing),
        },
    )
