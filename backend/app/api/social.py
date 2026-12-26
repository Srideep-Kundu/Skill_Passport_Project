from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import SessionLocal, get_session
from app.core.security import decode_access_token, require_role
from app.models.domain import Role, Student
from app.schemas.social import (
    SocialApplicationDecisionRequest,
    SocialBlockedUserOut,
    SocialCareerMilestoneSelectableOut,
    SocialCollaborationApplyRequest,
    SocialCollaborationDetailOut,
    SocialCommentCreate,
    SocialCommentOut,
    SocialCommentUpdate,
    SocialConnectionRequestOut,
    SocialConnectionSendRequest,
    SocialConversationOut,
    SocialConversationRequestDecision,
    SocialConversationSettingsUpdate,
    SocialDiscoveryPanelOut,
    SocialEditMessageRequest,
    SocialEvidenceSelectableOut,
    SocialFeedbackRequestOut,
    SocialFeedPageOut,
    SocialLinkPreviewOut,
    SocialMediaAttachmentOut,
    SocialMessageOut,
    SocialMessageReactionRequest,
    SocialMessagesPageOut,
    SocialNetworkOverviewOut,
    SocialNotificationsListOut,
    SocialPollVoteRequest,
    SocialPostCreate,
    SocialPostOut,
    SocialPostUpdate,
    SocialPrivacyPreferencesOut,
    SocialPrivacyPreferencesUpdate,
    SocialPublicProfileOut,
    SocialReactionRequest,
    SocialReportCreate,
    SocialSendMessageRequest,
    SocialSkillExchangeDecisionRequest,
    SocialSkillExchangeOfferOut,
    SocialSkillExchangeRequestCreate,
    SocialStartConversationRequest,
    validate_safe_http_url,
)
from app.services.rate_limit_service import enforce_rate_limit
from app.services.social_feed_service import (
    _build_link_preview,
    apply_to_collaboration,
    create_comment,
    create_post,
    decide_collaboration_application,
    decide_skill_exchange_request,
    delete_comment,
    delete_post,
    get_discovery_panel,
    get_feed,
    get_single_post,
    hide_post,
    list_comments,
    list_compatible_skill_exchanges,
    list_selectable_career_milestones,
    list_selectable_verified_evidence,
    mark_feedback_comment_helpful,
    request_skill_exchange,
    set_collaboration_status,
    set_feedback_request_status,
    toggle_bookmark,
    toggle_follow_discussion,
    toggle_post_reaction,
    update_comment,
    update_post,
    vote_poll,
)
from app.services.social_media_service import (
    authorize_and_serve_media,
    upload_social_media,
)
from app.services.social_messaging_service import (
    decide_message_request,
    delete_message,
    edit_message,
    emit_typing_indicator,
    get_conversation_messages,
    list_conversations,
    mark_conversation_read,
    send_message,
    start_or_get_conversation,
    toggle_message_reaction,
    update_conversation_settings,
)
from app.services.social_network_service import (
    get_network_overview,
    get_public_profile,
    remove_connection_by_user,
    respond_connection_request,
    send_connection_request,
    toggle_follow,
)
from app.services.social_notification_service import (
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)
from app.services.social_privacy_service import (
    block_user,
    create_report,
    get_or_create_privacy_preferences,
    list_blocked_users,
    serialize_privacy_preferences,
    unblock_user,
    update_privacy_preferences,
)
from app.services.social_realtime import INSTANCE_ID, realtime_hub

router = APIRouter(prefix="/social", tags=["social"])
StudentDep = Annotated[Student, Depends(require_role(Role.student.value))]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
_optional_bearer = HTTPBearer(auto_error=False)


class LinkPreviewPayload(BaseModel):
    url: str


async def _authenticate_student_token(
    session: AsyncSession, token: str | None
) -> Student | None:
    if not token:
        return None
    try:
        subject, role = decode_access_token(token)
    except HTTPException:
        return None
    if role != Role.student.value:
        return None
    return (await session.scalars(select(Student).where(Student.id == subject))).first()


@router.get("/feed", response_model=SocialFeedPageOut)
async def fetch_social_feed(
    student: StudentDep,
    session: SessionDep,
    filter: Annotated[str, Query(max_length=32)] = "for_you",
    tag: Annotated[str | None, Query(max_length=60)] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    author_id: Annotated[uuid.UUID | None, Query()] = None,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> SocialFeedPageOut:
    return await get_feed(
        session,
        student,
        feed_filter=filter,
        tag=tag,
        search=search,
        author_id=author_id,
        cursor=cursor,
        limit=limit,
    )


@router.get("/discovery", response_model=SocialDiscoveryPanelOut)
async def fetch_discovery_panel(
    student: StudentDep, session: SessionDep
) -> SocialDiscoveryPanelOut:
    return await get_discovery_panel(session, student)


@router.get("/evidence-options", response_model=list[SocialEvidenceSelectableOut])
async def fetch_selectable_evidence(
    student: StudentDep, session: SessionDep
) -> list[SocialEvidenceSelectableOut]:
    return await list_selectable_verified_evidence(session, student.id)


@router.get("/milestone-options", response_model=list[SocialCareerMilestoneSelectableOut])
async def fetch_selectable_milestones(
    student: StudentDep, session: SessionDep
) -> list[SocialCareerMilestoneSelectableOut]:
    return await list_selectable_career_milestones(session, student.id)


@router.post("/link-preview", response_model=SocialLinkPreviewOut)
async def generate_link_preview(
    payload: LinkPreviewPayload, student: StudentDep
) -> SocialLinkPreviewOut:
    validated = validate_safe_http_url(payload.url)
    preview = _build_link_preview(validated)
    if preview is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Valid http/https URL required.")
    return SocialLinkPreviewOut(**preview)


@router.post("/posts", response_model=SocialPostOut, status_code=status.HTTP_201_CREATED)
async def create_social_post(
    payload: SocialPostCreate, student: StudentDep, session: SessionDep
) -> SocialPostOut:
    settings = get_settings()
    await enforce_rate_limit(
        "social_post", str(student.id), settings.social_post_rate_limit_per_minute
    )
    out = await create_post(session, student, payload)
    await session.commit()
    return out


@router.get("/posts/{post_id}", response_model=SocialPostOut)
async def fetch_single_post(
    post_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> SocialPostOut:
    return await get_single_post(session, student, post_id)


@router.patch("/posts/{post_id}", response_model=SocialPostOut)
async def update_social_post(
    post_id: uuid.UUID,
    payload: SocialPostUpdate,
    student: StudentDep,
    session: SessionDep,
) -> SocialPostOut:
    out = await update_post(session, student, post_id, payload)
    await session.commit()
    return out


@router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_social_post(
    post_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> None:
    await delete_post(session, student, post_id)
    await session.commit()


@router.post("/posts/{post_id}/reactions")
async def react_to_post(
    post_id: uuid.UUID,
    payload: SocialReactionRequest,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, Any]:
    res = await toggle_post_reaction(session, student, post_id, payload.reaction_type)
    await session.commit()
    return res


@router.post("/posts/{post_id}/vote")
async def vote_on_poll(
    post_id: uuid.UUID,
    payload: SocialPollVoteRequest,
    student: StudentDep,
    session: SessionDep,
):
    options = await vote_poll(session, student, post_id, payload.option_id)
    await session.commit()
    return options


@router.post("/posts/{post_id}/bookmark")
async def toggle_post_bookmark(
    post_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, bool]:
    bookmarked = await toggle_bookmark(session, student, post_id)
    await session.commit()
    return {"bookmarked": bookmarked}


@router.post("/posts/{post_id}/hide")
async def hide_feed_post(
    post_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, bool]:
    await hide_post(session, student, post_id)
    await session.commit()
    return {"hidden": True}


@router.post("/posts/{post_id}/follow-discussion")
async def toggle_post_discussion_follow(
    post_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, bool]:
    following = await toggle_follow_discussion(session, student, post_id)
    await session.commit()
    return {"following": following}


@router.get("/posts/{post_id}/comments", response_model=list[SocialCommentOut])
async def fetch_post_comments(
    post_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> list[SocialCommentOut]:
    return await list_comments(session, student, post_id)


@router.post(
    "/posts/{post_id}/comments",
    response_model=SocialCommentOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_post_comment(
    post_id: uuid.UUID,
    payload: SocialCommentCreate,
    student: StudentDep,
    session: SessionDep,
) -> SocialCommentOut:
    out = await create_comment(session, student, post_id, payload)
    await session.commit()
    return out


@router.patch("/comments/{comment_id}", response_model=SocialCommentOut)
async def edit_post_comment(
    comment_id: uuid.UUID,
    payload: SocialCommentUpdate,
    student: StudentDep,
    session: SessionDep,
) -> SocialCommentOut:
    out = await update_comment(session, student, comment_id, payload)
    await session.commit()
    return out


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post_comment(
    comment_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> None:
    await delete_comment(session, student, comment_id)
    await session.commit()


@router.post(
    "/posts/{post_id}/feedback/helpful/{comment_id}",
    response_model=SocialFeedbackRequestOut,
)
async def mark_comment_helpful(
    post_id: uuid.UUID,
    comment_id: uuid.UUID,
    student: StudentDep,
    session: SessionDep,
) -> SocialFeedbackRequestOut:
    out = await mark_feedback_comment_helpful(session, student, post_id, comment_id)
    await session.commit()
    return out


@router.post("/posts/{post_id}/feedback/status", response_model=SocialFeedbackRequestOut)
async def update_feedback_status(
    post_id: uuid.UUID,
    student: StudentDep,
    session: SessionDep,
    new_status: str = Query(..., pattern="^(open|closed)$"),
) -> SocialFeedbackRequestOut:
    out = await set_feedback_request_status(session, student, post_id, new_status)
    await session.commit()
    return out


@router.post(
    "/posts/{post_id}/collaborations/apply",
    response_model=SocialCollaborationDetailOut,
)
async def apply_collaboration(
    post_id: uuid.UUID,
    payload: SocialCollaborationApplyRequest,
    student: StudentDep,
    session: SessionDep,
) -> SocialCollaborationDetailOut:
    out = await apply_to_collaboration(
        session, student, post_id, payload.desired_role, payload.pitch
    )
    await session.commit()
    return out


@router.post(
    "/collaborations/applications/{application_id}/decide",
    response_model=SocialCollaborationDetailOut,
)
async def decide_collaboration_app(
    application_id: uuid.UUID,
    payload: SocialApplicationDecisionRequest,
    student: StudentDep,
    session: SessionDep,
) -> SocialCollaborationDetailOut:
    out = await decide_collaboration_application(
        session, student, application_id, payload.status, payload.reviewer_note
    )
    await session.commit()
    return out


@router.post(
    "/posts/{post_id}/collaborations/status",
    response_model=SocialCollaborationDetailOut,
)
async def update_collaboration_status(
    post_id: uuid.UUID,
    student: StudentDep,
    session: SessionDep,
    new_status: str = Query(..., pattern="^(open|closed)$"),
) -> SocialCollaborationDetailOut:
    out = await set_collaboration_status(session, student, post_id, new_status)
    await session.commit()
    return out


@router.get(
    "/skill-exchanges/compatible",
    response_model=list[SocialSkillExchangeOfferOut],
)
async def fetch_compatible_skill_exchanges(
    student: StudentDep, session: SessionDep
) -> list[SocialSkillExchangeOfferOut]:
    return await list_compatible_skill_exchanges(session, student)


@router.post(
    "/skill-exchanges/{offer_id}/request",
    response_model=SocialSkillExchangeOfferOut,
)
async def send_skill_exchange_request(
    offer_id: uuid.UUID,
    payload: SocialSkillExchangeRequestCreate,
    student: StudentDep,
    session: SessionDep,
) -> SocialSkillExchangeOfferOut:
    out = await request_skill_exchange(
        session,
        student,
        offer_id,
        payload.offered_skill,
        payload.requested_skill,
        payload.message,
    )
    await session.commit()
    return out


@router.post("/skill-exchanges/requests/{request_id}/decide")
async def decide_skill_exchange(
    request_id: uuid.UUID,
    payload: SocialSkillExchangeDecisionRequest,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, Any]:
    res = await decide_skill_exchange_request(
        session, student, request_id, payload.status
    )
    await session.commit()
    return res


@router.post(
    "/media",
    response_model=SocialMediaAttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_media_file(
    student: StudentDep,
    session: SessionDep,
    file: Annotated[UploadFile, File(...)],
) -> SocialMediaAttachmentOut:
    settings = get_settings()
    await enforce_rate_limit(
        "social_upload", str(student.id), settings.social_upload_rate_limit_per_minute
    )
    out = await upload_social_media(session, student.id, file)
    await session.commit()
    return out


@router.get("/media/{media_id}")
async def download_media_file(
    media_id: uuid.UUID,
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_optional_bearer)] = None,
    token: Annotated[str | None, Query()] = None,
):
    raw_token = credentials.credentials if credentials else token
    student = await _authenticate_student_token(session, raw_token)
    if student is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
    return await authorize_and_serve_media(session, student, media_id)


@router.get("/network", response_model=SocialNetworkOverviewOut)
async def fetch_network_overview(
    student: StudentDep,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=120)] = None,
) -> SocialNetworkOverviewOut:
    return await get_network_overview(session, student, query=q)


@router.get("/profile/{student_id}", response_model=SocialPublicProfileOut)
async def fetch_social_profile(
    student_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> SocialPublicProfileOut:
    feed_page = await get_feed(
        session, student, feed_filter="latest", author_id=student_id, limit=6
    )
    return await get_public_profile(
        session, student, student_id, recent_posts=feed_page.items
    )


@router.post(
    "/connections",
    response_model=SocialConnectionRequestOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_connection_request(
    payload: SocialConnectionSendRequest,
    student: StudentDep,
    session: SessionDep,
) -> SocialConnectionRequestOut:
    settings = get_settings()
    await enforce_rate_limit(
        "social_connection",
        str(student.id),
        settings.social_connection_rate_limit_per_minute,
    )
    out = await send_connection_request(
        session, student, payload.recipient_id, payload.message
    )
    await session.commit()
    return out


@router.post("/connections/{connection_id}/{action}")
async def act_on_connection_request(
    connection_id: uuid.UUID,
    action: str,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, str]:
    await respond_connection_request(session, student, connection_id, action)
    await session.commit()
    return {"status": action}


@router.delete("/connections/user/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_connection(
    user_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> None:
    await remove_connection_by_user(session, student.id, user_id)
    await session.commit()


@router.post("/follow/{student_id}")
async def toggle_follow_student(
    student_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, bool]:
    following = await toggle_follow(session, student.id, student_id)
    await session.commit()
    return {"following": following}


@router.get("/privacy", response_model=SocialPrivacyPreferencesOut)
async def fetch_privacy_settings(
    student: StudentDep, session: SessionDep
) -> SocialPrivacyPreferencesOut:
    prefs = await get_or_create_privacy_preferences(session, student.id)
    await session.commit()
    return serialize_privacy_preferences(prefs)


@router.patch("/privacy", response_model=SocialPrivacyPreferencesOut)
async def save_privacy_settings(
    payload: SocialPrivacyPreferencesUpdate,
    student: StudentDep,
    session: SessionDep,
) -> SocialPrivacyPreferencesOut:
    out = await update_privacy_preferences(session, student.id, payload)
    await session.commit()
    return out


@router.get("/blocks", response_model=list[SocialBlockedUserOut])
async def fetch_blocked_accounts(
    student: StudentDep, session: SessionDep
) -> list[SocialBlockedUserOut]:
    return await list_blocked_users(session, student.id)


@router.post("/blocks/{student_id}")
async def block_student(
    student_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, bool]:
    await block_user(session, student.id, student_id)
    await session.commit()
    return {"blocked": True}


@router.delete("/blocks/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unblock_student(
    student_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> None:
    await unblock_user(session, student.id, student_id)
    await session.commit()


@router.post("/reports", status_code=status.HTTP_201_CREATED)
async def submit_report(
    payload: SocialReportCreate, student: StudentDep, session: SessionDep
) -> dict[str, str]:
    report_id = await create_report(session, student.id, payload)
    await session.commit()
    return {"report_id": str(report_id)}


@router.get("/conversations", response_model=list[SocialConversationOut])
async def fetch_conversations(
    student: StudentDep,
    session: SessionDep,
    include_archived: bool = Query(default=False),
) -> list[SocialConversationOut]:
    return await list_conversations(session, student, include_archived=include_archived)


@router.post("/conversations", response_model=SocialConversationOut)
async def open_conversation(
    payload: SocialStartConversationRequest,
    student: StudentDep,
    session: SessionDep,
) -> SocialConversationOut:
    out = await start_or_get_conversation(session, student, payload.recipient_id)
    await session.commit()
    return out


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=SocialMessagesPageOut,
)
async def fetch_messages(
    conversation_id: uuid.UUID,
    student: StudentDep,
    session: SessionDep,
    cursor: str | None = Query(default=None, max_length=256),
    limit: int = Query(default=40, ge=1, le=100),
) -> SocialMessagesPageOut:
    out = await get_conversation_messages(
        session, student, conversation_id, cursor=cursor, limit=limit
    )
    await session.commit()
    return out


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=SocialMessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_message(
    conversation_id: uuid.UUID,
    payload: SocialSendMessageRequest,
    student: StudentDep,
    session: SessionDep,
) -> SocialMessageOut:
    settings = get_settings()
    await enforce_rate_limit(
        "social_message",
        str(student.id),
        settings.social_message_rate_limit_per_minute,
    )
    out = await send_message(session, student, conversation_id, payload)
    await session.commit()
    return out


@router.patch("/messages/{message_id}", response_model=SocialMessageOut)
async def patch_message(
    message_id: uuid.UUID,
    payload: SocialEditMessageRequest,
    student: StudentDep,
    session: SessionDep,
) -> SocialMessageOut:
    out = await edit_message(session, student, message_id, payload)
    await session.commit()
    return out


@router.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_message(
    message_id: uuid.UUID,
    student: StudentDep,
    session: SessionDep,
    scope: str = Query(default="self", pattern="^(self|everyone)$"),
) -> None:
    await delete_message(session, student, message_id, scope=scope)
    await session.commit()


@router.post("/messages/{message_id}/reactions", response_model=SocialMessageOut)
async def react_to_message(
    message_id: uuid.UUID,
    payload: SocialMessageReactionRequest,
    student: StudentDep,
    session: SessionDep,
) -> SocialMessageOut:
    out = await toggle_message_reaction(session, student, message_id, payload.emoji)
    await session.commit()
    return out


@router.post("/conversations/{conversation_id}/read")
async def read_conversation(
    conversation_id: uuid.UUID,
    student: StudentDep,
    session: SessionDep,
    message_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, bool]:
    await mark_conversation_read(session, student, conversation_id, message_id)
    await session.commit()
    return {"read": True}


@router.post("/conversations/{conversation_id}/request-decision")
async def resolve_message_request(
    conversation_id: uuid.UUID,
    payload: SocialConversationRequestDecision,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, str]:
    await decide_message_request(session, student, conversation_id, payload.decision)
    await session.commit()
    return {"status": payload.decision}


@router.patch("/conversations/{conversation_id}/settings")
async def patch_conversation_settings(
    conversation_id: uuid.UUID,
    payload: SocialConversationSettingsUpdate,
    student: StudentDep,
    session: SessionDep,
) -> dict[str, bool]:
    await update_conversation_settings(
        session,
        student,
        conversation_id,
        muted=payload.muted,
        archived=payload.archived,
    )
    await session.commit()
    return {"updated": True}


@router.get("/notifications", response_model=SocialNotificationsListOut)
async def fetch_notifications(
    student: StudentDep,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
) -> SocialNotificationsListOut:
    return await list_notifications(session, student.id, limit=limit)


@router.post("/notifications/{notification_id}/read")
async def read_single_notification(
    notification_id: uuid.UUID, student: StudentDep, session: SessionDep
) -> dict[str, bool]:
    await mark_notification_read(session, student.id, notification_id)
    await session.commit()
    return {"read": True}


@router.post("/notifications/read-all")
async def read_all_notifications(
    student: StudentDep, session: SessionDep
) -> dict[str, bool]:
    await mark_all_notifications_read(session, student.id)
    await session.commit()
    return {"read": True}


@router.websocket("/ws")
async def social_websocket(
    websocket: WebSocket, token: Annotated[str | None, Query()] = None
) -> None:
    logger = logging.getLogger(__name__)
    await websocket.accept()
    student_id: uuid.UUID | None = None

    async with SessionLocal() as session:
        if not token:
            try:
                raw_init = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
                init_msg = json.loads(raw_init)
                if isinstance(init_msg, dict) and init_msg.get("type") == "auth":
                    token = init_msg.get("token")
            except (WebSocketDisconnect, ValueError, TypeError, TimeoutError, RuntimeError):
                await websocket.close(code=4401)
                return
        student = await _authenticate_student_token(session, token)
        if student is None:
            await websocket.close(code=4401)
            return
        student_id = student.id

    assert student_id is not None
    await realtime_hub.register(student_id, websocket)
    await websocket.send_text(
        json.dumps({"type": "connected", "user_id": str(student_id)})
    )

    redis_task: asyncio.Task[None] | None = None
    stop_redis = asyncio.Event()
    settings = get_settings()
    redis_url = settings.redis_url
    if redis_url:

        async def _listen_redis() -> None:
            try:
                client = Redis.from_url(redis_url, socket_connect_timeout=1.0)
                pubsub = client.pubsub()
                await pubsub.subscribe(f"skill-passport:social:events:{student_id}")
                try:
                    while not stop_redis.is_set():
                        msg = await pubsub.get_message(
                            ignore_subscribe_messages=True, timeout=0.25
                        )
                        if not msg:
                            await asyncio.sleep(0.05)
                            continue
                        raw = msg.get("data")
                        if isinstance(raw, bytes):
                            raw = raw.decode()
                        if not isinstance(raw, str):
                            continue
                        parsed = json.loads(raw)
                        if parsed.get("origin") == INSTANCE_ID:
                            continue
                        await websocket.send_text(raw)
                finally:
                    try:
                        await asyncio.wait_for(
                            pubsub.unsubscribe(
                                f"skill-passport:social:events:{student_id}"
                            ),
                            timeout=0.25,
                        )
                    except (RedisError, OSError, TimeoutError) as exc:
                        logger.debug("social_ws_pubsub_unsubscribe_failed", extra={"error": str(exc)})
                    try:
                        await asyncio.wait_for(pubsub.aclose(), timeout=0.25)
                    except (RedisError, OSError, TimeoutError) as exc:
                        logger.debug("social_ws_pubsub_close_failed", extra={"error": str(exc)})
                    try:
                        await asyncio.wait_for(client.aclose(), timeout=0.25)
                    except (RedisError, OSError, TimeoutError) as exc:
                        logger.debug("social_ws_redis_close_failed", extra={"error": str(exc)})
            except asyncio.CancelledError:
                return
            except (RedisError, OSError, WebSocketDisconnect, ValueError, RuntimeError) as exc:
                logger.debug("social_ws_redis_listener_stopped", extra={"error": str(exc)})
                return

        redis_task = asyncio.create_task(_listen_redis())

    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                event = json.loads(raw_text)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            ev_type = str(event.get("type") or "")
            if ev_type == "ping":
                await realtime_hub.touch_presence(student_id, online=True)
                await websocket.send_text(json.dumps({"type": "pong"}))
                continue

            async with SessionLocal() as session:
                current_student = await session.get(Student, student_id)
                if current_student is None:
                    break
                try:
                    if ev_type == "typing":
                        conv_id = uuid.UUID(str(event.get("conversation_id")))
                        await emit_typing_indicator(
                            session,
                            current_student,
                            conv_id,
                            bool(event.get("is_typing", False)),
                        )
                    elif ev_type == "conversation.read":
                        conv_id = uuid.UUID(str(event.get("conversation_id")))
                        msg_id_raw = event.get("message_id")
                        msg_id = uuid.UUID(str(msg_id_raw)) if msg_id_raw else None
                        await mark_conversation_read(
                            session, current_student, conv_id, msg_id
                        )
                        await session.commit()
                    elif ev_type == "message.send":
                        await enforce_rate_limit(
                            "social_message",
                            str(student_id),
                            settings.social_message_rate_limit_per_minute,
                        )
                        conv_id = uuid.UUID(str(event.get("conversation_id")))
                        payload = SocialSendMessageRequest(
                            body=str(event.get("body") or ""),
                            reply_to_message_id=uuid.UUID(
                                str(event["reply_to_message_id"])
                            )
                            if event.get("reply_to_message_id")
                            else None,
                            attachment_ids=[
                                uuid.UUID(str(aid))
                                for aid in (event.get("attachment_ids") or [])
                            ],
                            client_message_id=str(event["client_message_id"])
                            if event.get("client_message_id")
                            else None,
                        )
                        await send_message(session, current_student, conv_id, payload)
                        await session.commit()
                except HTTPException as exc:
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "error",
                                "status_code": exc.status_code,
                                "detail": exc.detail,
                            }
                        )
                    )
                except (ValidationError, ValueError, TypeError, RuntimeError) as exc:
                    logger.debug("social_ws_payload_invalid", extra={"error": str(exc)})
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "error",
                                "status_code": 400,
                                "detail": "Invalid WebSocket payload.",
                            }
                        )
                    )
    except WebSocketDisconnect:
        pass
    finally:
        stop_redis.set()
        if redis_task is not None:
            redis_task.cancel()
            try:
                await asyncio.wait_for(
                    asyncio.gather(redis_task, return_exceptions=True), timeout=0.5
                )
            except (TimeoutError, RuntimeError) as exc:
                logger.debug("social_ws_redis_cleanup_timeout", extra={"error": str(exc)})
        await realtime_hub.unregister(student_id, websocket)
