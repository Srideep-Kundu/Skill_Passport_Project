from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import Field, field_validator

from app.schemas.contracts import APIModel

VisibilityScope = Literal["public", "connections", "institution", "private"]
ConnectionPolicy = Literal["everyone", "same_institution", "mutual_connections", "nobody"]
MessagePolicy = Literal["everyone", "connections_only", "message_requests", "nobody"]
PostType = Literal[
    "text",
    "media",
    "link",
    "poll",
    "project_showcase",
    "achievement",
    "collaboration",
    "skill_exchange",
    "feedback_request",
    "repost",
]
ReactionType = Literal["appreciate", "celebrate", "insightful", "support", "curious"]
CollaborationType = Literal["hackathon", "academic", "research", "open_source", "startup"]
FeedbackCategory = Literal[
    "resume",
    "github_project",
    "portfolio",
    "academic_project",
    "professional_dev",
]
ReportTargetType = Literal["post", "comment", "user", "conversation", "message"]

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SCRIPT_TAG_RE = re.compile(r"<\s*/?\s*script[^>]*>", re.IGNORECASE)
_INLINE_EVENT_RE = re.compile(r"\bon(?:load|error|click|mouseover|focus)\s*=", re.IGNORECASE)


def sanitize_social_text(value: str | None) -> str:
    """Strip unsafe control characters and inline script artifacts while keeping normal prose."""
    if not value:
        return ""
    cleaned = _CONTROL_CHAR_RE.sub("", value)
    cleaned = _SCRIPT_TAG_RE.sub("", cleaned)
    cleaned = _INLINE_EVENT_RE.sub("", cleaned)
    return cleaned.strip()


def validate_safe_http_url(url: str | None) -> str | None:
    if url is None:
        return None
    stripped = url.strip()
    if not stripped:
        return None
    parsed = urlparse(stripped)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL must be a valid http or https address.")
    return stripped


class SocialPrivacyPreferencesOut(APIModel):
    student_id: uuid.UUID
    profile_visibility: VisibilityScope
    avatar_visibility: VisibilityScope
    default_post_visibility: VisibilityScope
    connection_request_policy: ConnectionPolicy
    message_policy: MessagePolicy
    show_activity_status: bool
    show_read_receipts: bool
    discoverable: bool
    notification_preferences: dict[str, bool] = Field(default_factory=dict)
    updated_at: datetime


class SocialPrivacyPreferencesUpdate(APIModel):
    profile_visibility: VisibilityScope | None = None
    avatar_visibility: VisibilityScope | None = None
    default_post_visibility: VisibilityScope | None = None
    connection_request_policy: ConnectionPolicy | None = None
    message_policy: MessagePolicy | None = None
    show_activity_status: bool | None = None
    show_read_receipts: bool | None = None
    discoverable: bool | None = None
    notification_preferences: dict[str, bool] | None = None


class SocialBlockedUserOut(APIModel):
    student_id: uuid.UUID
    full_name: str
    university: str | None = None
    profile_picture_url: str | None = None
    blocked_at: datetime


class SocialAuthorSummary(APIModel):
    id: uuid.UUID
    full_name: str
    profile_picture_url: str | None = None
    university: str | None = None
    graduation_year: int | None = None
    headline: str | None = None
    verified_skills_count: int = 0
    is_online: bool = False


class SocialEvidenceSelectableOut(APIModel):
    source_kind: str
    source_id: uuid.UUID
    title: str
    subtitle: str | None = None
    verification_tier: str
    external_url: str | None = None
    verified_date: datetime | None = None
    skill_name: str | None = None


class SocialCareerMilestoneSelectableOut(APIModel):
    milestone_kind: str
    source_id: uuid.UUID
    title: str
    subtitle: str | None = None
    achieved_at: datetime | None = None
    verification_tier: str = "verified"
    external_url: str | None = None


class SocialEvidenceCardOut(APIModel):
    id: uuid.UUID
    source_kind: str
    source_id: uuid.UUID | None = None
    verification_tier: str
    snapshot_json: dict[str, Any] = Field(default_factory=dict)


class SocialMediaAttachmentOut(APIModel):
    id: uuid.UUID
    media_kind: Literal["image", "video", "document"]
    original_filename: str
    mime_type: str
    size_bytes: int
    download_url: str
    thumbnail_url: str | None = None
    created_at: datetime


class SocialPollOptionOut(APIModel):
    id: uuid.UUID
    option_index: int
    label: str
    votes_count: int = 0
    voted_by_me: bool = False


class SocialCollaborationApplicationOut(APIModel):
    id: uuid.UUID
    collaboration_id: uuid.UUID
    applicant: SocialAuthorSummary
    desired_role: str
    pitch: str
    status: str
    reviewer_note: str | None = None
    created_at: datetime


class SocialCollaborationDetailOut(APIModel):
    id: uuid.UUID
    post_id: uuid.UUID
    project_title: str
    collaboration_type: str
    required_skills: list[str] = Field(default_factory=list)
    available_roles: list[str] = Field(default_factory=list)
    team_size: int
    deadline: datetime | None = None
    existing_members: list[dict[str, Any]] = Field(default_factory=list)
    status: str
    applications_count: int = 0
    my_application_status: str | None = None
    applications: list[SocialCollaborationApplicationOut] = Field(default_factory=list)


class SocialSkillExchangeRequestOut(APIModel):
    id: uuid.UUID
    offer_id: uuid.UUID
    requester: SocialAuthorSummary
    offered_skill: str
    requested_skill: str
    message: str
    status: str
    created_at: datetime


class SocialSkillExchangeOfferOut(APIModel):
    id: uuid.UUID
    post_id: uuid.UUID | None = None
    student: SocialAuthorSummary | None = None
    teach_skills: list[str] = Field(default_factory=list)
    learn_skills: list[str] = Field(default_factory=list)
    experience_level: str
    availability: str
    preferred_contact: str
    status: str
    compatibility_reason: str | None = None
    my_request_status: str | None = None
    requests: list[SocialSkillExchangeRequestOut] = Field(default_factory=list)


class SocialFeedbackRequestOut(APIModel):
    id: uuid.UUID
    post_id: uuid.UUID
    category: str
    target_ref_id: uuid.UUID | None = None
    target_url: str | None = None
    status: str
    helpful_comment_id: uuid.UUID | None = None


class SocialPostRepostPreviewOut(APIModel):
    id: uuid.UUID
    author: SocialAuthorSummary
    post_type: str
    title: str | None = None
    content: str
    created_at: datetime
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class SocialPostOut(APIModel):
    id: uuid.UUID
    author: SocialAuthorSummary
    post_type: str
    title: str | None = None
    content: str
    visibility: str
    is_draft: bool
    hashtags: list[str] = Field(default_factory=list)
    mentions: list[uuid.UUID] = Field(default_factory=list)
    link_url: str | None = None
    link_preview: dict[str, Any] | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    media: list[SocialMediaAttachmentOut] = Field(default_factory=list)
    evidence_items: list[SocialEvidenceCardOut] = Field(default_factory=list)
    poll_options: list[SocialPollOptionOut] = Field(default_factory=list)
    collaboration: SocialCollaborationDetailOut | None = None
    skill_exchange: SocialSkillExchangeOfferOut | None = None
    feedback_request: SocialFeedbackRequestOut | None = None
    repost_of: SocialPostRepostPreviewOut | None = None
    reaction_counts: dict[str, int] = Field(default_factory=dict)
    total_reactions: int = 0
    my_reaction: str | None = None
    comments_count: int = 0
    reposts_count: int = 0
    is_bookmarked: bool = False
    is_following_discussion: bool = False
    created_at: datetime
    updated_at: datetime


class SocialFeedPageOut(APIModel):
    items: list[SocialPostOut]
    next_cursor: str | None = None
    has_more: bool = False


class SocialEvidenceAttachmentInput(APIModel):
    source_kind: Literal[
        "evidence",
        "skill",
        "achievement",
        "assessment",
        "digilocker",
        "github",
        "resume",
        "linkedin",
    ]
    source_id: uuid.UUID


class SocialCollaborationInput(APIModel):
    project_title: str = Field(..., min_length=2, max_length=200)
    collaboration_type: CollaborationType = "hackathon"
    required_skills: list[str] = Field(default_factory=list, max_length=20)
    available_roles: list[str] = Field(default_factory=list, max_length=15)
    team_size: int = Field(default=4, ge=2, le=20)
    deadline: datetime | None = None
    existing_members: list[dict[str, Any]] = Field(default_factory=list, max_length=20)


class SocialSkillExchangeInput(APIModel):
    teach_skills: list[str] = Field(..., min_length=1, max_length=15)
    learn_skills: list[str] = Field(..., min_length=1, max_length=15)
    experience_level: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    availability: str = Field(default="Weekends / Flexible", max_length=160)
    preferred_contact: Literal["lumina_messages", "scheduled_call", "async_review"] = (
        "lumina_messages"
    )


class SocialFeedbackRequestInput(APIModel):
    category: FeedbackCategory
    target_ref_id: uuid.UUID | None = None
    target_url: str | None = Field(default=None, max_length=2048)

    @field_validator("target_url")
    @classmethod
    def _check_target_url(cls, value: str | None) -> str | None:
        return validate_safe_http_url(value)


class SocialPostCreate(APIModel):
    post_type: PostType = "text"
    title: str | None = Field(default=None, max_length=240)
    content: str = Field(default="", max_length=10000)
    visibility: VisibilityScope | None = None
    is_draft: bool = False
    media_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    link_url: str | None = Field(default=None, max_length=2048)
    poll_options: list[str] = Field(default_factory=list, max_length=6)
    evidence_attachments: list[SocialEvidenceAttachmentInput] = Field(
        default_factory=list, max_length=6
    )
    collaboration: SocialCollaborationInput | None = None
    skill_exchange: SocialSkillExchangeInput | None = None
    feedback_request: SocialFeedbackRequestInput | None = None
    repost_of_id: uuid.UUID | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_social_text(value)
        return cleaned or None

    @field_validator("content")
    @classmethod
    def _clean_content(cls, value: str) -> str:
        return sanitize_social_text(value)

    @field_validator("link_url")
    @classmethod
    def _check_link_url(cls, value: str | None) -> str | None:
        return validate_safe_http_url(value)


class SocialPostUpdate(APIModel):
    title: str | None = Field(default=None, max_length=240)
    content: str | None = Field(default=None, max_length=10000)
    visibility: VisibilityScope | None = None
    is_draft: bool | None = None
    link_url: str | None = Field(default=None, max_length=2048)
    metadata_json: dict[str, Any] | None = None

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_social_text(value) or None

    @field_validator("content")
    @classmethod
    def _clean_content(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_social_text(value)

    @field_validator("link_url")
    @classmethod
    def _check_link_url(cls, value: str | None) -> str | None:
        return validate_safe_http_url(value)


class SocialReactionRequest(APIModel):
    reaction_type: ReactionType


class SocialPollVoteRequest(APIModel):
    option_id: uuid.UUID


class SocialCommentCreate(APIModel):
    content: str = Field(..., min_length=1, max_length=4000)
    parent_comment_id: uuid.UUID | None = None

    @field_validator("content")
    @classmethod
    def _clean_comment(cls, value: str) -> str:
        cleaned = sanitize_social_text(value)
        if not cleaned:
            raise ValueError("Comment cannot be empty.")
        return cleaned


class SocialCommentUpdate(APIModel):
    content: str = Field(..., min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def _clean_comment(cls, value: str) -> str:
        cleaned = sanitize_social_text(value)
        if not cleaned:
            raise ValueError("Comment cannot be empty.")
        return cleaned


class SocialCommentOut(APIModel):
    id: uuid.UUID
    post_id: uuid.UUID
    author: SocialAuthorSummary
    parent_comment_id: uuid.UUID | None = None
    content: str
    is_helpful: bool = False
    reaction_counts: dict[str, int] = Field(default_factory=dict)
    reacted_by_me: bool = False
    replies: list[SocialCommentOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class SocialCollaborationApplyRequest(APIModel):
    desired_role: str = Field(..., min_length=1, max_length=120)
    pitch: str = Field(default="", max_length=2000)

    @field_validator("desired_role", "pitch")
    @classmethod
    def _clean_fields(cls, value: str) -> str:
        return sanitize_social_text(value)


class SocialApplicationDecisionRequest(APIModel):
    status: Literal["accepted", "rejected"]
    reviewer_note: str | None = Field(default=None, max_length=500)


class SocialSkillExchangeRequestCreate(APIModel):
    offered_skill: str = Field(..., min_length=1, max_length=120)
    requested_skill: str = Field(..., min_length=1, max_length=120)
    message: str = Field(default="", max_length=1500)


class SocialSkillExchangeDecisionRequest(APIModel):
    status: Literal["accepted", "declined"]


class SocialNetworkUserOut(APIModel):
    id: uuid.UUID
    full_name: str
    profile_picture_url: str | None = None
    university: str | None = None
    graduation_year: int | None = None
    headline: str | None = None
    target_roles: list[str] = Field(default_factory=list)
    top_skills: list[str] = Field(default_factory=list)
    verified_skills_count: int = 0
    mutual_connections_count: int = 0
    recommendation_reasons: list[str] = Field(default_factory=list)
    match_score: float = 0.0
    connection_status: Literal[
        "none", "pending_sent", "pending_received", "connected"
    ] = "none"
    connection_id: uuid.UUID | None = None
    is_following: bool = False
    is_follower: bool = False
    is_online: bool = False


class SocialConnectionRequestOut(APIModel):
    id: uuid.UUID
    requester: SocialNetworkUserOut
    recipient: SocialNetworkUserOut
    status: str
    message: str | None = None
    created_at: datetime


class SocialConnectionSendRequest(APIModel):
    recipient_id: uuid.UUID
    message: str | None = Field(default=None, max_length=500)

    @field_validator("message")
    @classmethod
    def _clean_message(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_social_text(value) or None


class SocialNetworkOverviewOut(APIModel):
    suggested: list[SocialNetworkUserOut] = Field(default_factory=list)
    connections: list[SocialNetworkUserOut] = Field(default_factory=list)
    received_requests: list[SocialConnectionRequestOut] = Field(default_factory=list)
    sent_requests: list[SocialConnectionRequestOut] = Field(default_factory=list)
    followers: list[SocialNetworkUserOut] = Field(default_factory=list)
    following: list[SocialNetworkUserOut] = Field(default_factory=list)


class SocialPublicProfileOut(APIModel):
    id: uuid.UUID
    full_name: str
    profile_picture_url: str | None = None
    profile_visibility: VisibilityScope
    university: str | None = None
    graduation_year: int | None = None
    headline: str | None = None
    career_goals: dict[str, Any] | None = None
    verified_skills: list[dict[str, Any]] = Field(default_factory=list)
    achievements: list[dict[str, Any]] = Field(default_factory=list)
    recent_posts: list[SocialPostOut] = Field(default_factory=list)
    mutual_connections_count: int = 0
    connection_status: Literal[
        "none", "pending_sent", "pending_received", "connected", "self"
    ] = "none"
    connection_id: uuid.UUID | None = None
    is_following: bool = False
    is_online: bool = False
    can_message: bool = True
    restricted_notice: str | None = None


class SocialMessageReactionSummaryOut(APIModel):
    emoji: str
    count: int
    reacted_by_me: bool


class SocialMessageReplyPreviewOut(APIModel):
    id: uuid.UUID
    sender_id: uuid.UUID
    sender_name: str
    body: str
    is_deleted: bool = False


class SocialMessageOut(APIModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    client_message_id: str | None = None
    body: str
    reply_to: SocialMessageReplyPreviewOut | None = None
    attachments: list[SocialMediaAttachmentOut] = Field(default_factory=list)
    reactions: list[SocialMessageReactionSummaryOut] = Field(default_factory=list)
    edited_at: datetime | None = None
    deleted_for_everyone: bool = False
    delivered_at: datetime | None = None
    read_by_recipient: bool = False
    created_at: datetime


class SocialConversationOut(APIModel):
    id: uuid.UUID
    peer: SocialAuthorSummary
    request_status: str
    initiated_by_id: uuid.UUID
    is_request_for_me: bool = False
    muted: bool = False
    archived: bool = False
    unread_count: int = 0
    last_message: SocialMessageOut | None = None
    last_message_at: datetime | None = None
    updated_at: datetime


class SocialMessagesPageOut(APIModel):
    conversation: SocialConversationOut
    messages: list[SocialMessageOut]
    next_cursor: str | None = None
    has_more: bool = False


class SocialStartConversationRequest(APIModel):
    recipient_id: uuid.UUID


class SocialSendMessageRequest(APIModel):
    body: str = Field(default="", max_length=6000)
    reply_to_message_id: uuid.UUID | None = None
    attachment_ids: list[uuid.UUID] = Field(default_factory=list, max_length=5)
    client_message_id: str | None = Field(default=None, max_length=64)

    @field_validator("body")
    @classmethod
    def _clean_body(cls, value: str) -> str:
        return sanitize_social_text(value)


class SocialEditMessageRequest(APIModel):
    body: str = Field(..., min_length=1, max_length=6000)

    @field_validator("body")
    @classmethod
    def _clean_body(cls, value: str) -> str:
        cleaned = sanitize_social_text(value)
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


class SocialMessageReactionRequest(APIModel):
    emoji: str = Field(..., min_length=1, max_length=16)


class SocialConversationSettingsUpdate(APIModel):
    muted: bool | None = None
    archived: bool | None = None


class SocialConversationRequestDecision(APIModel):
    decision: Literal["accept", "decline"]


class SocialNotificationOut(APIModel):
    id: uuid.UUID
    actor: SocialAuthorSummary | None = None
    notification_type: str
    entity_type: str | None = None
    entity_id: uuid.UUID | None = None
    title: str
    body: str
    action_url: str | None = None
    is_read: bool
    created_at: datetime


class SocialNotificationsListOut(APIModel):
    items: list[SocialNotificationOut]
    unread_count: int = 0


class SocialReportCreate(APIModel):
    target_type: ReportTargetType
    target_id: uuid.UUID
    reason: str = Field(..., min_length=2, max_length=80)
    details: str | None = Field(default=None, max_length=2000)

    @field_validator("reason", "details")
    @classmethod
    def _clean_report(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_social_text(value) or None


class SocialLinkPreviewOut(APIModel):
    url: str
    title: str
    description: str
    domain: str


class SocialDiscoveryPanelOut(APIModel):
    suggested_connections: list[SocialNetworkUserOut] = Field(default_factory=list)
    collaboration_opportunities: list[SocialPostOut] = Field(default_factory=list)
    compatible_skill_exchanges: list[SocialSkillExchangeOfferOut] = Field(
        default_factory=list
    )
    trending_discussions: list[SocialPostOut] = Field(default_factory=list)


SocialCommentOut.model_rebuild()
