import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.db import Base
from app.models.domain import Json, Timestamped


class SocialPrivacyPreference(Base):
    __tablename__ = "social_privacy_preferences"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"),
        primary_key=True,
    )
    profile_visibility: Mapped[str] = mapped_column(
        String(24), default="public", nullable=False
    )  # public, connections, institution, private
    avatar_visibility: Mapped[str] = mapped_column(
        String(24),
        default="private",
        server_default="private",
        nullable=False,
    )
    default_post_visibility: Mapped[str] = mapped_column(
        String(24), default="public", nullable=False
    )  # public, connections, institution, private
    connection_request_policy: Mapped[str] = mapped_column(
        String(32), default="everyone", nullable=False
    )  # everyone, same_institution, mutual_connections, nobody
    message_policy: Mapped[str] = mapped_column(
        String(32), default="message_requests", nullable=False
    )  # everyone, connections_only, message_requests, nobody
    show_activity_status: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    show_read_receipts: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    discoverable: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    notification_preferences: Mapped[dict[str, Any]] = mapped_column(
        Json,
        default=lambda: {
            "connections": True,
            "messages": True,
            "posts": True,
            "collaborations": True,
            "skill_exchange": True,
        },
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialPost(Timestamped, Base):
    __tablename__ = "social_posts"
    __table_args__ = (
        Index("ix_social_posts_feed_stream", "is_deleted", "is_draft", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    author_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    post_type: Mapped[str] = mapped_column(
        String(32), default="text", nullable=False, index=True
    )  # text, media, link, poll, project_showcase, achievement, collaboration, skill_exchange, feedback_request, repost
    title: Mapped[str | None] = mapped_column(String(240))
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    visibility: Mapped[str] = mapped_column(
        String(24), default="public", nullable=False, index=True
    )  # public, connections, institution, private
    is_draft: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    repost_of_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("social_posts.id", ondelete="SET NULL"), index=True
    )
    hashtags: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    mentions: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    link_url: Mapped[str | None] = mapped_column(String(2048))
    link_preview: Mapped[dict[str, Any] | None] = mapped_column(Json)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        Json, default=dict, nullable=False
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialPostEvidence(Timestamped, Base):
    __tablename__ = "social_post_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_kind: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # evidence, skill, achievement, assessment, digilocker, github, resume, linkedin
    source_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    verification_tier: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(
        Json, default=dict, nullable=False
    )


class SocialPostReaction(Timestamped, Base):
    __tablename__ = "social_post_reactions"
    __table_args__ = (
        UniqueConstraint("post_id", "user_id", name="uq_social_post_reaction"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reaction_type: Mapped[str] = mapped_column(
        String(24), nullable=False
    )  # appreciate, celebrate, insightful, support, curious
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialComment(Timestamped, Base):
    __tablename__ = "social_comments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_comment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("social_comments.id", ondelete="CASCADE"), index=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_helpful: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialCommentReaction(Timestamped, Base):
    __tablename__ = "social_comment_reactions"
    __table_args__ = (
        UniqueConstraint("comment_id", "user_id", name="uq_social_comment_reaction"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    comment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_comments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reaction_type: Mapped[str] = mapped_column(
        String(24), default="appreciate", nullable=False
    )


class SocialBookmark(Timestamped, Base):
    __tablename__ = "social_bookmarks"
    __table_args__ = (
        UniqueConstraint("post_id", "user_id", name="uq_social_bookmark"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )


class SocialHiddenPost(Timestamped, Base):
    __tablename__ = "social_hidden_posts"
    __table_args__ = (
        UniqueConstraint("post_id", "user_id", name="uq_social_hidden_post"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )


class SocialDiscussionFollow(Timestamped, Base):
    __tablename__ = "social_discussion_follows"
    __table_args__ = (
        UniqueConstraint("post_id", "user_id", name="uq_social_discussion_follow"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )


class SocialPollOption(Timestamped, Base):
    __tablename__ = "social_poll_options"
    __table_args__ = (
        UniqueConstraint("post_id", "option_index", name="uq_social_poll_option_idx"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    option_index: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)


class SocialPollVote(Timestamped, Base):
    __tablename__ = "social_poll_votes"
    __table_args__ = (
        UniqueConstraint("post_id", "user_id", name="uq_social_poll_vote"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    option_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_poll_options.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )


class SocialCollaborationDetail(Timestamped, Base):
    __tablename__ = "social_collaboration_details"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    project_title: Mapped[str] = mapped_column(String(200), nullable=False)
    collaboration_type: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # hackathon, academic, research, open_source, startup
    required_skills: Mapped[list[str]] = mapped_column(
        Json, default=list, nullable=False
    )
    available_roles: Mapped[list[str]] = mapped_column(
        Json, default=list, nullable=False
    )
    team_size: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    existing_members: Mapped[list[dict[str, Any]]] = mapped_column(
        Json, default=list, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), default="open", nullable=False, index=True
    )  # open, closed
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialCollaborationApplication(Timestamped, Base):
    __tablename__ = "social_collaboration_applications"
    __table_args__ = (
        UniqueConstraint(
            "collaboration_id", "applicant_id", name="uq_social_collab_application"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    collaboration_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_collaboration_details.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    applicant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    desired_role: Mapped[str] = mapped_column(String(120), nullable=False)
    pitch: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="pending", nullable=False, index=True
    )  # pending, accepted, rejected
    reviewer_note: Mapped[str | None] = mapped_column(String(500))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialSkillExchangeOffer(Timestamped, Base):
    __tablename__ = "social_skill_exchange_offers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), unique=True, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    teach_skills: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    learn_skills: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    experience_level: Mapped[str] = mapped_column(
        String(32), default="intermediate", nullable=False
    )
    availability: Mapped[str] = mapped_column(
        String(160), default="Weekends / Flexible", nullable=False
    )
    preferred_contact: Mapped[str] = mapped_column(
        String(40), default="lumina_messages", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), default="open", nullable=False, index=True
    )  # open, closed
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialSkillExchangeRequest(Timestamped, Base):
    __tablename__ = "social_skill_exchange_requests"
    __table_args__ = (
        UniqueConstraint(
            "offer_id", "requester_id", name="uq_social_skill_exchange_req"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    offer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_skill_exchange_offers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requester_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    offered_skill: Mapped[str] = mapped_column(String(120), nullable=False)
    requested_skill: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="pending", nullable=False, index=True
    )  # pending, accepted, declined
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialFeedbackRequest(Timestamped, Base):
    __tablename__ = "social_feedback_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    category: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # resume, github_project, portfolio, academic_project, professional_dev
    target_ref_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    target_url: Mapped[str | None] = mapped_column(String(2048))
    status: Mapped[str] = mapped_column(
        String(24), default="open", nullable=False, index=True
    )  # open, closed
    helpful_comment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("social_comments.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialConnection(Timestamped, Base):
    __tablename__ = "social_connections"
    __table_args__ = (
        CheckConstraint("requester_id <> recipient_id", name="ck_social_conn_not_self"),
        Index("ix_social_connections_pair", "requester_id", "recipient_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    requester_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recipient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(24), default="pending", nullable=False, index=True
    )  # pending, accepted, declined, cancelled
    message: Mapped[str | None] = mapped_column(String(500))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialFollow(Timestamped, Base):
    __tablename__ = "social_follows"
    __table_args__ = (
        CheckConstraint("follower_id <> following_id", name="ck_social_follow_not_self"),
        UniqueConstraint("follower_id", "following_id", name="uq_social_follow"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    follower_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    following_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )


class SocialBlock(Timestamped, Base):
    __tablename__ = "social_blocks"
    __table_args__ = (
        CheckConstraint("blocker_id <> blocked_id", name="ck_social_block_not_self"),
        UniqueConstraint("blocker_id", "blocked_id", name="uq_social_block"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    blocker_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    blocked_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )


class SocialReport(Timestamped, Base):
    __tablename__ = "social_reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    reporter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # post, comment, user, conversation, message
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(24), default="open", nullable=False, index=True
    )


class SocialConversation(Timestamped, Base):
    __tablename__ = "social_conversations"
    __table_args__ = (
        CheckConstraint("user_a_id <> user_b_id", name="ck_social_conv_not_self"),
        UniqueConstraint("user_a_id", "user_b_id", name="uq_social_conversation_pair"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_a_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_b_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    initiated_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    request_status: Mapped[str] = mapped_column(
        String(24), default="accepted", nullable=False, index=True
    )  # accepted, pending, declined
    last_message_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SocialConversationParticipantState(Base):
    __tablename__ = "social_conversation_participant_states"
    __table_args__ = (
        UniqueConstraint("conversation_id", "user_id", name="uq_social_conv_participant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    muted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cleared_before_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_read_message_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    last_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SocialMessage(Timestamped, Base):
    __tablename__ = "social_messages"
    __table_args__ = (
        UniqueConstraint(
            "conversation_id",
            "sender_id",
            "client_message_id",
            name="uq_social_message_idempotency",
        ),
        Index("ix_social_messages_conv_created", "conversation_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reply_to_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("social_messages.id", ondelete="SET NULL")
    )
    client_message_id: Mapped[str | None] = mapped_column(String(64))
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_for_everyone_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SocialMediaAttachment(Timestamped, Base):
    __tablename__ = "social_media_attachments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    uploader_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    post_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("social_posts.id", ondelete="CASCADE"), index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("social_messages.id", ondelete="CASCADE"), index=True
    )
    media_kind: Mapped[str] = mapped_column(
        String(24), nullable=False
    )  # image, video, document
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    thumbnail_key: Mapped[str | None] = mapped_column(String(255))
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)


class SocialMessageHidden(Timestamped, Base):
    __tablename__ = "social_message_hidden"
    __table_args__ = (
        UniqueConstraint("message_id", "user_id", name="uq_social_message_hidden"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_messages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )


class SocialMessageReaction(Timestamped, Base):
    __tablename__ = "social_message_reactions"
    __table_args__ = (
        UniqueConstraint(
            "message_id", "user_id", "emoji", name="uq_social_message_reaction"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_messages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    emoji: Mapped[str] = mapped_column(String(32), nullable=False)


class SocialNotification(Timestamped, Base):
    __tablename__ = "social_notifications"
    __table_args__ = (
        Index(
            "ix_social_notifications_recipient_read",
            "recipient_id",
            "is_read",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    recipient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), index=True
    )
    notification_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(32))
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(String(500), nullable=False)
    action_url: Mapped[str | None] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    dedupe_key: Mapped[str | None] = mapped_column(String(160), index=True)
