"""Add Social Networking Module tables

Revision ID: 0031_social_networking_module
Revises: 0030_student_profile_picture
Create Date: 2026-12-26
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0031_social_networking_module"
down_revision = "0030_student_profile_picture"
branch_labels = None
depends_on = None


def _json_type() -> sa.types.TypeEngine:
    return sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    json_type = _json_type()

    if "social_privacy_preferences" not in existing:
        op.create_table(
            "social_privacy_preferences",
            sa.Column("student_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("profile_visibility", sa.String(length=24), nullable=False, server_default="public"),
            sa.Column("default_post_visibility", sa.String(length=24), nullable=False, server_default="public"),
            sa.Column("connection_request_policy", sa.String(length=32), nullable=False, server_default="everyone"),
            sa.Column("message_policy", sa.String(length=32), nullable=False, server_default="message_requests"),
            sa.Column("show_activity_status", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("show_read_receipts", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("discoverable", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("notification_preferences", json_type, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    if "social_posts" not in existing:
        op.create_table(
            "social_posts",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("author_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("post_type", sa.String(length=32), nullable=False, server_default="text"),
            sa.Column("title", sa.String(length=240), nullable=True),
            sa.Column("content", sa.Text(), nullable=False, server_default=""),
            sa.Column("visibility", sa.String(length=24), nullable=False, server_default="public"),
            sa.Column("is_draft", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("repost_of_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("hashtags", json_type, nullable=False),
            sa.Column("mentions", json_type, nullable=False),
            sa.Column("link_url", sa.String(length=2048), nullable=True),
            sa.Column("link_preview", json_type, nullable=True),
            sa.Column("metadata_json", json_type, nullable=False),
            sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_posts_author_id", "social_posts", ["author_id"])
        op.create_index("ix_social_posts_post_type", "social_posts", ["post_type"])
        op.create_index("ix_social_posts_visibility", "social_posts", ["visibility"])
        op.create_index("ix_social_posts_is_draft", "social_posts", ["is_draft"])
        op.create_index("ix_social_posts_is_deleted", "social_posts", ["is_deleted"])
        op.create_index("ix_social_posts_repost_of_id", "social_posts", ["repost_of_id"])
        op.create_index("ix_social_posts_feed_stream", "social_posts", ["is_deleted", "is_draft", "created_at"])

    if "social_post_evidence" not in existing:
        op.create_table(
            "social_post_evidence",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("source_kind", sa.String(length=40), nullable=False),
            sa.Column("source_id", sa.Uuid(), nullable=True),
            sa.Column("verification_tier", sa.String(length=32), nullable=False, server_default="unverified"),
            sa.Column("snapshot_json", json_type, nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_post_evidence_post_id", "social_post_evidence", ["post_id"])
        op.create_index("ix_social_post_evidence_source_id", "social_post_evidence", ["source_id"])

    if "social_post_reactions" not in existing:
        op.create_table(
            "social_post_reactions",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("reaction_type", sa.String(length=24), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("post_id", "user_id", name="uq_social_post_reaction"),
        )
        op.create_index("ix_social_post_reactions_post_id", "social_post_reactions", ["post_id"])
        op.create_index("ix_social_post_reactions_user_id", "social_post_reactions", ["user_id"])

    if "social_comments" not in existing:
        op.create_table(
            "social_comments",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("author_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("parent_comment_id", sa.Uuid(), sa.ForeignKey("social_comments.id", ondelete="CASCADE"), nullable=True),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("is_helpful", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_comments_post_id", "social_comments", ["post_id"])
        op.create_index("ix_social_comments_author_id", "social_comments", ["author_id"])
        op.create_index("ix_social_comments_parent_comment_id", "social_comments", ["parent_comment_id"])

    if "social_comment_reactions" not in existing:
        op.create_table(
            "social_comment_reactions",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("comment_id", sa.Uuid(), sa.ForeignKey("social_comments.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("reaction_type", sa.String(length=24), nullable=False, server_default="appreciate"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("comment_id", "user_id", name="uq_social_comment_reaction"),
        )
        op.create_index("ix_social_comment_reactions_comment_id", "social_comment_reactions", ["comment_id"])
        op.create_index("ix_social_comment_reactions_user_id", "social_comment_reactions", ["user_id"])

    if "social_bookmarks" not in existing:
        op.create_table(
            "social_bookmarks",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("post_id", "user_id", name="uq_social_bookmark"),
        )
        op.create_index("ix_social_bookmarks_post_id", "social_bookmarks", ["post_id"])
        op.create_index("ix_social_bookmarks_user_id", "social_bookmarks", ["user_id"])

    if "social_hidden_posts" not in existing:
        op.create_table(
            "social_hidden_posts",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("post_id", "user_id", name="uq_social_hidden_post"),
        )
        op.create_index("ix_social_hidden_posts_post_id", "social_hidden_posts", ["post_id"])
        op.create_index("ix_social_hidden_posts_user_id", "social_hidden_posts", ["user_id"])

    if "social_discussion_follows" not in existing:
        op.create_table(
            "social_discussion_follows",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("post_id", "user_id", name="uq_social_discussion_follow"),
        )
        op.create_index("ix_social_discussion_follows_post_id", "social_discussion_follows", ["post_id"])
        op.create_index("ix_social_discussion_follows_user_id", "social_discussion_follows", ["user_id"])

    if "social_poll_options" not in existing:
        op.create_table(
            "social_poll_options",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("option_index", sa.Integer(), nullable=False),
            sa.Column("label", sa.String(length=160), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("post_id", "option_index", name="uq_social_poll_option_idx"),
        )
        op.create_index("ix_social_poll_options_post_id", "social_poll_options", ["post_id"])

    if "social_poll_votes" not in existing:
        op.create_table(
            "social_poll_votes",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("option_id", sa.Uuid(), sa.ForeignKey("social_poll_options.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("post_id", "user_id", name="uq_social_poll_vote"),
        )
        op.create_index("ix_social_poll_votes_post_id", "social_poll_votes", ["post_id"])
        op.create_index("ix_social_poll_votes_option_id", "social_poll_votes", ["option_id"])
        op.create_index("ix_social_poll_votes_user_id", "social_poll_votes", ["user_id"])

    if "social_collaboration_details" not in existing:
        op.create_table(
            "social_collaboration_details",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("project_title", sa.String(length=200), nullable=False),
            sa.Column("collaboration_type", sa.String(length=40), nullable=False),
            sa.Column("required_skills", json_type, nullable=False),
            sa.Column("available_roles", json_type, nullable=False),
            sa.Column("team_size", sa.Integer(), nullable=False, server_default="4"),
            sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
            sa.Column("existing_members", json_type, nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_collaboration_details_post_id", "social_collaboration_details", ["post_id"])
        op.create_index("ix_social_collaboration_details_status", "social_collaboration_details", ["status"])

    if "social_collaboration_applications" not in existing:
        op.create_table(
            "social_collaboration_applications",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("collaboration_id", sa.Uuid(), sa.ForeignKey("social_collaboration_details.id", ondelete="CASCADE"), nullable=False),
            sa.Column("applicant_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("desired_role", sa.String(length=120), nullable=False),
            sa.Column("pitch", sa.Text(), nullable=False, server_default=""),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
            sa.Column("reviewer_note", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("collaboration_id", "applicant_id", name="uq_social_collab_application"),
        )
        op.create_index("ix_social_collaboration_applications_collaboration_id", "social_collaboration_applications", ["collaboration_id"])
        op.create_index("ix_social_collaboration_applications_applicant_id", "social_collaboration_applications", ["applicant_id"])
        op.create_index("ix_social_collaboration_applications_status", "social_collaboration_applications", ["status"])

    if "social_skill_exchange_offers" not in existing:
        op.create_table(
            "social_skill_exchange_offers",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=True, unique=True),
            sa.Column("student_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("teach_skills", json_type, nullable=False),
            sa.Column("learn_skills", json_type, nullable=False),
            sa.Column("experience_level", sa.String(length=32), nullable=False, server_default="intermediate"),
            sa.Column("availability", sa.String(length=160), nullable=False, server_default="Weekends / Flexible"),
            sa.Column("preferred_contact", sa.String(length=40), nullable=False, server_default="lumina_messages"),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_skill_exchange_offers_post_id", "social_skill_exchange_offers", ["post_id"])
        op.create_index("ix_social_skill_exchange_offers_student_id", "social_skill_exchange_offers", ["student_id"])
        op.create_index("ix_social_skill_exchange_offers_status", "social_skill_exchange_offers", ["status"])

    if "social_skill_exchange_requests" not in existing:
        op.create_table(
            "social_skill_exchange_requests",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("offer_id", sa.Uuid(), sa.ForeignKey("social_skill_exchange_offers.id", ondelete="CASCADE"), nullable=False),
            sa.Column("requester_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("offered_skill", sa.String(length=120), nullable=False),
            sa.Column("requested_skill", sa.String(length=120), nullable=False),
            sa.Column("message", sa.Text(), nullable=False, server_default=""),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("offer_id", "requester_id", name="uq_social_skill_exchange_req"),
        )
        op.create_index("ix_social_skill_exchange_requests_offer_id", "social_skill_exchange_requests", ["offer_id"])
        op.create_index("ix_social_skill_exchange_requests_requester_id", "social_skill_exchange_requests", ["requester_id"])
        op.create_index("ix_social_skill_exchange_requests_status", "social_skill_exchange_requests", ["status"])

    if "social_feedback_requests" not in existing:
        op.create_table(
            "social_feedback_requests",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("category", sa.String(length=40), nullable=False),
            sa.Column("target_ref_id", sa.Uuid(), nullable=True),
            sa.Column("target_url", sa.String(length=2048), nullable=True),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
            sa.Column("helpful_comment_id", sa.Uuid(), sa.ForeignKey("social_comments.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_feedback_requests_post_id", "social_feedback_requests", ["post_id"])
        op.create_index("ix_social_feedback_requests_status", "social_feedback_requests", ["status"])

    if "social_connections" not in existing:
        op.create_table(
            "social_connections",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("requester_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("recipient_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
            sa.Column("message", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("requester_id <> recipient_id", name="ck_social_conn_not_self"),
        )
        op.create_index("ix_social_connections_requester_id", "social_connections", ["requester_id"])
        op.create_index("ix_social_connections_recipient_id", "social_connections", ["recipient_id"])
        op.create_index("ix_social_connections_status", "social_connections", ["status"])
        op.create_index("ix_social_connections_pair", "social_connections", ["requester_id", "recipient_id"])

    if "social_follows" not in existing:
        op.create_table(
            "social_follows",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("follower_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("following_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("follower_id <> following_id", name="ck_social_follow_not_self"),
            sa.UniqueConstraint("follower_id", "following_id", name="uq_social_follow"),
        )
        op.create_index("ix_social_follows_follower_id", "social_follows", ["follower_id"])
        op.create_index("ix_social_follows_following_id", "social_follows", ["following_id"])

    if "social_blocks" not in existing:
        op.create_table(
            "social_blocks",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("blocker_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("blocked_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("blocker_id <> blocked_id", name="ck_social_block_not_self"),
            sa.UniqueConstraint("blocker_id", "blocked_id", name="uq_social_block"),
        )
        op.create_index("ix_social_blocks_blocker_id", "social_blocks", ["blocker_id"])
        op.create_index("ix_social_blocks_blocked_id", "social_blocks", ["blocked_id"])

    if "social_reports" not in existing:
        op.create_table(
            "social_reports",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("reporter_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("target_type", sa.String(length=32), nullable=False),
            sa.Column("target_id", sa.Uuid(), nullable=False),
            sa.Column("reason", sa.String(length=80), nullable=False),
            sa.Column("details", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_reports_reporter_id", "social_reports", ["reporter_id"])
        op.create_index("ix_social_reports_target_type", "social_reports", ["target_type"])
        op.create_index("ix_social_reports_target_id", "social_reports", ["target_id"])
        op.create_index("ix_social_reports_status", "social_reports", ["status"])

    if "social_conversations" not in existing:
        op.create_table(
            "social_conversations",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("user_a_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_b_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("initiated_by_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("request_status", sa.String(length=24), nullable=False, server_default="accepted"),
            sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("user_a_id <> user_b_id", name="ck_social_conv_not_self"),
            sa.UniqueConstraint("user_a_id", "user_b_id", name="uq_social_conversation_pair"),
        )
        op.create_index("ix_social_conversations_user_a_id", "social_conversations", ["user_a_id"])
        op.create_index("ix_social_conversations_user_b_id", "social_conversations", ["user_b_id"])
        op.create_index("ix_social_conversations_request_status", "social_conversations", ["request_status"])
        op.create_index("ix_social_conversations_last_message_at", "social_conversations", ["last_message_at"])

    if "social_conversation_participant_states" not in existing:
        op.create_table(
            "social_conversation_participant_states",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("social_conversations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("muted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("cleared_before_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_read_message_id", sa.Uuid(), nullable=True),
            sa.Column("last_read_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("conversation_id", "user_id", name="uq_social_conv_participant"),
        )
        op.create_index("ix_social_conversation_participant_states_conversation_id", "social_conversation_participant_states", ["conversation_id"])
        op.create_index("ix_social_conversation_participant_states_user_id", "social_conversation_participant_states", ["user_id"])

    if "social_messages" not in existing:
        op.create_table(
            "social_messages",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("social_conversations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("sender_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("reply_to_message_id", sa.Uuid(), sa.ForeignKey("social_messages.id", ondelete="SET NULL"), nullable=True),
            sa.Column("client_message_id", sa.String(length=64), nullable=True),
            sa.Column("body", sa.Text(), nullable=False, server_default=""),
            sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("deleted_for_everyone_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("conversation_id", "sender_id", "client_message_id", name="uq_social_message_idempotency"),
        )
        op.create_index("ix_social_messages_conversation_id", "social_messages", ["conversation_id"])
        op.create_index("ix_social_messages_sender_id", "social_messages", ["sender_id"])
        op.create_index("ix_social_messages_conv_created", "social_messages", ["conversation_id", "created_at"])

    if "social_media_attachments" not in existing:
        op.create_table(
            "social_media_attachments",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("uploader_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("post_id", sa.Uuid(), sa.ForeignKey("social_posts.id", ondelete="CASCADE"), nullable=True),
            sa.Column("message_id", sa.Uuid(), sa.ForeignKey("social_messages.id", ondelete="CASCADE"), nullable=True),
            sa.Column("media_kind", sa.String(length=24), nullable=False),
            sa.Column("storage_key", sa.String(length=255), nullable=False, unique=True),
            sa.Column("thumbnail_key", sa.String(length=255), nullable=True),
            sa.Column("original_filename", sa.String(length=255), nullable=False),
            sa.Column("mime_type", sa.String(length=120), nullable=False),
            sa.Column("size_bytes", sa.Integer(), nullable=False),
            sa.Column("checksum", sa.String(length=64), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_media_attachments_uploader_id", "social_media_attachments", ["uploader_id"])
        op.create_index("ix_social_media_attachments_post_id", "social_media_attachments", ["post_id"])
        op.create_index("ix_social_media_attachments_message_id", "social_media_attachments", ["message_id"])

    if "social_message_hidden" not in existing:
        op.create_table(
            "social_message_hidden",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("message_id", sa.Uuid(), sa.ForeignKey("social_messages.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("message_id", "user_id", name="uq_social_message_hidden"),
        )
        op.create_index("ix_social_message_hidden_message_id", "social_message_hidden", ["message_id"])
        op.create_index("ix_social_message_hidden_user_id", "social_message_hidden", ["user_id"])

    if "social_message_reactions" not in existing:
        op.create_table(
            "social_message_reactions",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("message_id", sa.Uuid(), sa.ForeignKey("social_messages.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("emoji", sa.String(length=32), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("message_id", "user_id", "emoji", name="uq_social_message_reaction"),
        )
        op.create_index("ix_social_message_reactions_message_id", "social_message_reactions", ["message_id"])
        op.create_index("ix_social_message_reactions_user_id", "social_message_reactions", ["user_id"])

    if "social_notifications" not in existing:
        op.create_table(
            "social_notifications",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("recipient_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="SET NULL"), nullable=True),
            sa.Column("notification_type", sa.String(length=48), nullable=False),
            sa.Column("entity_type", sa.String(length=32), nullable=True),
            sa.Column("entity_id", sa.Uuid(), nullable=True),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("body", sa.String(length=500), nullable=False),
            sa.Column("action_url", sa.String(length=255), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("dedupe_key", sa.String(length=160), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_social_notifications_recipient_id", "social_notifications", ["recipient_id"])
        op.create_index("ix_social_notifications_actor_id", "social_notifications", ["actor_id"])
        op.create_index("ix_social_notifications_is_read", "social_notifications", ["is_read"])
        op.create_index("ix_social_notifications_dedupe_key", "social_notifications", ["dedupe_key"])
        op.create_index("ix_social_notifications_recipient_read", "social_notifications", ["recipient_id", "is_read", "created_at"])


def downgrade() -> None:
    for table_name in (
        "social_notifications",
        "social_message_reactions",
        "social_message_hidden",
        "social_media_attachments",
        "social_messages",
        "social_conversation_participant_states",
        "social_conversations",
        "social_reports",
        "social_blocks",
        "social_follows",
        "social_connections",
        "social_feedback_requests",
        "social_skill_exchange_requests",
        "social_skill_exchange_offers",
        "social_collaboration_applications",
        "social_collaboration_details",
        "social_poll_votes",
        "social_poll_options",
        "social_discussion_follows",
        "social_hidden_posts",
        "social_bookmarks",
        "social_comment_reactions",
        "social_comments",
        "social_post_reactions",
        "social_post_evidence",
        "social_posts",
        "social_privacy_preferences",
    ):
        op.drop_table(table_name)
