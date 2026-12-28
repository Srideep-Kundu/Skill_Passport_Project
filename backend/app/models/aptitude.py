"""Normalized SQLAlchemy models for the Intelligent Aptitude Preparation & Assessment Platform."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.core.db import Base
from app.models.domain import Embedding, Json

# ---------------------------------------------------------------------------
# 1. Question Bank Taxonomy, Sources, Templates, Questions & Quality Pipeline
# ---------------------------------------------------------------------------


class AptitudeCategory(Base):
    __tablename__ = "aptitude_categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    topics: Mapped[list[AptitudeTopic]] = relationship(
        back_populates="category", cascade="all, delete-orphan"
    )


class AptitudeTopic(Base):
    __tablename__ = "aptitude_topics"
    __table_args__ = (
        UniqueConstraint("category_id", "slug", name="uq_aptitude_topic_category_slug"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_categories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    slug: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    subtopics: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    min_question_threshold: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    category: Mapped[AptitudeCategory] = relationship(back_populates="topics")


class QuestionSource(Base):
    __tablename__ = "aptitude_question_sources"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # external_api, dataset, python_generator, llm_generator, faculty, curated
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    license_name: Mapped[str] = mapped_column(String(120), default="Internal", nullable=False)
    attribution_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    target_weight_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    circuit_open_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class QuestionTemplate(Base):
    __tablename__ = "aptitude_question_templates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(96), unique=True, nullable=False, index=True)
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    generator_key: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    difficulty_min: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    difficulty_max: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    parameters_schema: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeQuestion(Base):
    __tablename__ = "aptitude_questions"
    __table_args__ = (
        CheckConstraint("difficulty >= 1 AND difficulty <= 5", name="ck_apt_q_difficulty"),
        Index("ix_apt_q_cat_topic_diff_status", "category_id", "topic_id", "difficulty", "status"),
        Index("ix_apt_q_status_verified", "status", "verified_for_proctored"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_topics.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    subtopic: Mapped[str | None] = mapped_column(String(120), nullable=True)
    difficulty: Mapped[int] = mapped_column(Integer, default=2, nullable=False)  # 1..5
    question_type: Mapped[str] = mapped_column(
        String(24), default="mcq", nullable=False
    )  # mcq, multi_select, numerical, true_false
    status: Mapped[str] = mapped_column(
        String(24), default="draft", nullable=False, index=True
    )  # draft, pending_validation, pending_review, approved, rejected, archived

    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    code_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    chart_spec: Mapped[dict[str, Any] | None] = mapped_column(Json, nullable=True)

    # Protected server-side grading fields — never expose before scored submission
    correct_answer: Mapped[dict[str, Any]] = mapped_column(Json, nullable=False)
    numerical_tolerance: Mapped[float] = mapped_column(Float, default=0.01, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    alternative_methods: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    shortcut_methods: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    concept_tags: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    estimated_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)

    # Provenance & licensing
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_question_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    license_name: Mapped[str] = mapped_column(String(120), default="Internal", nullable=False)
    attribution_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    generation_method: Mapped[str] = mapped_column(String(48), default="manual", nullable=False)
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_question_templates.id", ondelete="SET NULL"), nullable=True
    )
    generation_params: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)

    exact_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)

    verified_for_proctored: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    created_by_role: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Aggregate empirical item statistics (used only when sufficiently calibrated)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_response_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    irt_difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    irt_discrimination: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    options: Mapped[list[AptitudeQuestionOption]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="AptitudeQuestionOption.display_order",
    )


class AptitudeQuestionOption(Base):
    __tablename__ = "aptitude_question_options"
    __table_args__ = (
        UniqueConstraint("question_id", "option_key", name="uq_apt_opt_q_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    option_key: Mapped[str] = mapped_column(String(8), nullable=False)  # A, B, C, D, true, false
    label: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    question: Mapped[AptitudeQuestion] = relationship(back_populates="options")


class AptitudeQuestionVersion(Base):
    __tablename__ = "aptitude_question_versions"
    __table_args__ = (
        UniqueConstraint("question_id", "version", name="uq_apt_q_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(Json, nullable=False)
    change_note: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeQuestionValidationResult(Base):
    __tablename__ = "aptitude_question_validation_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage: Mapped[str] = mapped_column(String(48), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeQuestionReport(Base):
    __tablename__ = "aptitude_question_reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reason: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="open", nullable=False, index=True
    )  # open, resolved, dismissed
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AptitudeQuestionImportJob(Base):
    __tablename__ = "aptitude_question_import_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_question_sources.id", ondelete="SET NULL"), nullable=True
    )
    job_type: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # provider_sync, python_generation, llm_generation, csv_import, replenishment
    status: Mapped[str] = mapped_column(
        String(24), default="pending", nullable=False, index=True
    )  # pending, running, completed, failed, partial
    requested_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeQuestionEmbedding(Base):
    __tablename__ = "aptitude_question_embeddings"

    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), primary_key=True
    )
    embedding: Mapped[list[float]] = mapped_column(Embedding, nullable=False)
    provider: Mapped[str] = mapped_column(String(48), nullable=False)
    model: Mapped[str] = mapped_column(String(96), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, default=768, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# ---------------------------------------------------------------------------
# 2. Assessments, Company Patterns, Mock Tests & Verified Sessions
# ---------------------------------------------------------------------------


class AptitudeCompanyPattern(Base):
    __tablename__ = "aptitude_company_patterns"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    assessment_type: Mapped[str] = mapped_column(String(120), default="Company-Style Mock Test", nullable=False)
    section_distribution: Mapped[list[dict[str, Any]]] = mapped_column(Json, default=list, nullable=False)
    difficulty_distribution: Mapped[dict[str, int]] = mapped_column(Json, default=dict, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    positive_marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    negative_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    pattern_source: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AptitudeTestConfig(Base):
    __tablename__ = "aptitude_test_configs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    test_type: Mapped[str] = mapped_column(
        String(32), default="custom", nullable=False, index=True
    )  # full_length, sectional, topic, difficulty, company_style, custom, verified
    company_pattern_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_company_patterns.id", ondelete="SET NULL"), nullable=True
    )
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    positive_marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    negative_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    shuffle_questions: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    shuffle_options: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_proctoring: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_verified_assessment: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_scheduled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    passing_percentage: Mapped[float] = mapped_column(Float, default=60.0, nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    sections: Mapped[list[AptitudeTestSection]] = relationship(
        back_populates="test_config",
        cascade="all, delete-orphan",
        order_by="AptitudeTestSection.display_order",
    )


class AptitudeTestSection(Base):
    __tablename__ = "aptitude_test_sections"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    test_config_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_test_configs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_categories.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_topics.id", ondelete="SET NULL"), nullable=True
    )
    difficulty_min: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    difficulty_max: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    test_config: Mapped[AptitudeTestConfig] = relationship(back_populates="sections")


class AptitudeSession(Base):
    __tablename__ = "aptitude_sessions"
    __table_args__ = (
        Index("ix_apt_sess_student_mode_status", "student_id", "mode", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_config_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_test_configs.id", ondelete="SET NULL"), nullable=True
    )
    mode: Mapped[str] = mapped_column(
        String(32), default="practice", nullable=False
    )  # practice, adaptive_practice, mock_test, company_style, daily_challenge, verified_assessment, revision
    title: Mapped[str] = mapped_column(String(200), default="Aptitude Session", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="in_progress", nullable=False, index=True
    )  # in_progress, submitted, timed_out, abandoned

    is_timed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    positive_marks: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    negative_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    requires_proctoring: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_verified_assessment: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submission_idempotency_key: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True
    )

    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    raw_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    percentage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Integration with Proctoring & Skill Passport Evidence
    proctoring_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("proctoring_sessions.id", ondelete="SET NULL"), nullable=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )  # unverified, pending_review, verified, flagged
    integrity_review_status: Mapped[str] = mapped_column(
        String(32), default="not_required", nullable=False
    )  # not_required, clear, pending_manual_review, cleared, rejected
    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("evidence.id", ondelete="SET NULL"), nullable=True
    )
    category_breakdown: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)

    questions: Mapped[list[AptitudeSessionQuestion]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="AptitudeSessionQuestion.display_order",
    )


class AptitudeSessionQuestion(Base):
    __tablename__ = "aptitude_session_questions"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_apt_sess_q"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    question_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    section_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    option_order: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    session: Mapped[AptitudeSession] = relationship(back_populates="questions")


class AptitudeResponse(Base):
    __tablename__ = "aptitude_responses"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_apt_resp_sess_q"),
        Index("ix_apt_resp_student_created", "student_id", "answered_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    answer_payload: Mapped[dict[str, Any] | None] = mapped_column(Json, nullable=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    marks_awarded: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    marked_for_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    skipped: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mistake_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    mistake_confidence: Mapped[str | None] = mapped_column(String(24), nullable=True)
    mistake_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# ---------------------------------------------------------------------------
# 3. Learning Proficiency, Streaks, Daily Challenges, Revision, Roadmaps, Tutor
# ---------------------------------------------------------------------------


class AptitudeTopicProficiency(Base):
    __tablename__ = "aptitude_topic_proficiency"
    __table_args__ = (
        UniqueConstraint("student_id", "topic_id", name="uq_apt_prof_student_topic"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proficiency_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_response_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_difficulty: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    recent_outcomes: Mapped[list[dict[str, Any]]] = mapped_column(Json, default=list, nullable=False)
    irt_theta: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_practiced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AptitudeLearningStreak(Base):
    __tablename__ = "aptitude_learning_streaks"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    current_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    longest_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_active_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AptitudeDailyChallenge(Base):
    __tablename__ = "aptitude_daily_challenges"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    challenge_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False
    )
    bonus_xp: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeBookmark(Base):
    __tablename__ = "aptitude_bookmarks"
    __table_args__ = (
        UniqueConstraint("student_id", "question_id", name="uq_apt_bookmark_student_q"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    note: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeRevisionItem(Base):
    __tablename__ = "aptitude_revision_queue"
    __table_args__ = (
        UniqueConstraint("student_id", "question_id", name="uq_apt_rev_student_q"),
        Index("ix_apt_rev_student_next", "student_id", "next_review_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reason: Mapped[str] = mapped_column(String(32), default="incorrect", nullable=False)
    ease_factor: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    interval_days: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    repetitions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    priority_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    understood: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    next_review_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AptitudeRoadmap(Base):
    __tablename__ = "aptitude_roadmaps"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    target_companies: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    target_roles: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    placement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    daily_study_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    plan_payload: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AptitudeTutorMessage(Base):
    __tablename__ = "aptitude_tutor_messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user, assistant
    mode: Mapped[str] = mapped_column(String(32), default="hint", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provider_used: Mapped[str] = mapped_column(String(48), default="deterministic", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# ---------------------------------------------------------------------------
# 4. Arena (1v1 Battles, Ranked Elo, Daily Tournaments, Private Rooms)
# ---------------------------------------------------------------------------


class AptitudeRating(Base):
    __tablename__ = "aptitude_ratings"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    rating: Mapped[int] = mapped_column(Integer, default=1200, nullable=False, index=True)
    peak_rating: Mapped[int] = mapped_column(Integer, default=1200, nullable=False)
    placement_matches_played: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_ranked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    wins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    losses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    draws: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AptitudeArenaMatch(Base):
    __tablename__ = "aptitude_arena_matches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    mode: Mapped[str] = mapped_column(
        String(24), default="1v1", nullable=False, index=True
    )  # 1v1, ranked, tournament, room
    status: Mapped[str] = mapped_column(
        String(24), default="pending", nullable=False, index=True
    )  # pending, active, completed, cancelled, declined
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_categories.id", ondelete="SET NULL"), nullable=True
    )
    difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    question_ids: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    winner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), nullable=True
    )
    tournament_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_tournaments.id", ondelete="SET NULL"), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeArenaParticipant(Base):
    __tablename__ = "aptitude_arena_participants"
    __table_args__ = (
        UniqueConstraint("match_id", "student_id", name="uq_apt_arena_part"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_arena_matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invite_status: Mapped[str] = mapped_column(
        String(24), default="accepted", nullable=False
    )  # pending, accepted, declined
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    answered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rating_before: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rating_after: Mapped[int | None] = mapped_column(Integer, nullable=True)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeArenaResponse(Base):
    __tablename__ = "aptitude_arena_responses"
    __table_args__ = (
        UniqueConstraint("match_id", "student_id", "question_id", name="uq_apt_arena_resp"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_arena_matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_questions.id", ondelete="RESTRICT"), nullable=False
    )
    answer_payload: Mapped[dict[str, Any]] = mapped_column(Json, default=dict, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    points_awarded: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    response_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeRatingHistory(Base):
    __tablename__ = "aptitude_rating_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_arena_matches.id", ondelete="CASCADE"), nullable=False
    )
    rating_before: Mapped[int] = mapped_column(Integer, nullable=False)
    rating_after: Mapped[int] = mapped_column(Integer, nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeTournament(Base):
    __tablename__ = "aptitude_tournaments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_categories.id", ondelete="SET NULL"), nullable=True
    )
    difficulty_min: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    difficulty_max: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True
    )
    question_ids: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="scheduled", nullable=False, index=True
    )  # scheduled, active, completed
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudeTournamentRegistration(Base):
    __tablename__ = "aptitude_tournament_registrations"
    __table_args__ = (
        UniqueConstraint("tournament_id", "student_id", name="uq_apt_tourn_reg"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tournament_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aptitude_tournaments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_arena_matches.id", ondelete="SET NULL"), nullable=True
    )
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AptitudePrivateRoom(Base):
    __tablename__ = "aptitude_private_rooms"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    invite_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    host_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_categories.id", ondelete="SET NULL"), nullable=True
    )
    difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    question_count: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    match_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aptitude_arena_matches.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(24), default="waiting", nullable=False
    )  # waiting, active, completed
    member_ids: Mapped[list[str]] = mapped_column(Json, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
