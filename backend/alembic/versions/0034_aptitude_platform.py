"""Create Intelligent Aptitude Preparation & Assessment Platform tables.

Revision ID: 0034_aptitude_platform
Revises: 0033_institution_tenant_ids
"""

import sqlalchemy as sa

from alembic import op
from app.core.db import Base
from app.models import aptitude as aptitude_models  # noqa: F401

revision = "0034_aptitude_platform"
down_revision = "0033_institution_tenant_ids"
branch_labels = None
depends_on = None

APTITUDE_TABLE_NAMES = [
    "aptitude_categories",
    "aptitude_topics",
    "aptitude_question_sources",
    "aptitude_question_templates",
    "aptitude_questions",
    "aptitude_question_options",
    "aptitude_question_versions",
    "aptitude_question_validation_results",
    "aptitude_question_reports",
    "aptitude_question_import_jobs",
    "aptitude_question_embeddings",
    "aptitude_company_patterns",
    "aptitude_test_configs",
    "aptitude_test_sections",
    "aptitude_sessions",
    "aptitude_session_questions",
    "aptitude_responses",
    "aptitude_topic_proficiency",
    "aptitude_learning_streaks",
    "aptitude_daily_challenges",
    "aptitude_bookmarks",
    "aptitude_revision_queue",
    "aptitude_roadmaps",
    "aptitude_tutor_messages",
    "aptitude_ratings",
    "aptitude_tournaments",
    "aptitude_arena_matches",
    "aptitude_arena_participants",
    "aptitude_arena_responses",
    "aptitude_rating_history",
    "aptitude_tournament_registrations",
    "aptitude_private_rooms",
]


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
    tables = [
        Base.metadata.tables[name]
        for name in APTITUDE_TABLE_NAMES
        if name in Base.metadata.tables
    ]
    Base.metadata.create_all(bind=bind, tables=tables, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    tables = [
        Base.metadata.tables[name]
        for name in reversed(APTITUDE_TABLE_NAMES)
        if name in Base.metadata.tables
    ]
    Base.metadata.drop_all(bind=bind, tables=tables, checkfirst=True)
