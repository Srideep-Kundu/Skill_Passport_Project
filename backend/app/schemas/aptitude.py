"""Pydantic v2 request and response contracts for the Aptitude Platform.

Pre-submit question schemas (AptitudeQuestionSafeOut) intentionally omit
correct_answer, option is_correct flags, explanations, and shortcuts so answers
cannot leak before scored submission.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AptitudeBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AptitudeTopicOut(AptitudeBase):
    id: uuid.UUID
    category_id: uuid.UUID
    slug: str
    name: str
    subtopics: list[str] = Field(default_factory=list)
    approved_count: int = 0


class AptitudeCategoryOut(AptitudeBase):
    id: uuid.UUID
    slug: str
    name: str
    description: str
    display_order: int
    approved_count: int = 0
    topics: list[AptitudeTopicOut] = Field(default_factory=list)


class AptitudeOptionSafeOut(BaseModel):
    option_key: str
    label: str


class AptitudeQuestionSafeOut(BaseModel):
    id: uuid.UUID
    category_id: uuid.UUID
    category_name: str
    topic_id: uuid.UUID
    topic_name: str
    subtopic: str | None = None
    difficulty: int
    difficulty_label: str
    question_type: str
    prompt: str
    code_snippet: str | None = None
    code_language: str | None = None
    chart_spec: dict[str, Any] | None = None
    estimated_seconds: int
    section_name: str | None = None
    options: list[AptitudeOptionSafeOut] = Field(default_factory=list)
    is_bookmarked: bool = False
    saved_answer: dict[str, Any] | None = None
    marked_for_review: bool = False
    skipped: bool = False


class AptitudeQuestionReviewOut(AptitudeQuestionSafeOut):
    correct_answer: dict[str, Any]
    explanation: str
    alternative_methods: list[str] = Field(default_factory=list)
    shortcut_methods: list[str] = Field(default_factory=list)
    concept_tags: list[str] = Field(default_factory=list)
    license_name: str = "Internal"
    attribution_text: str = ""
    is_correct: bool | None = None
    marks_awarded: float = 0.0
    response_time_ms: int = 0
    mistake_type: str | None = None
    mistake_confidence: str | None = None
    mistake_note: str | None = None


class StartPracticeRequest(BaseModel):
    category_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    subtopic: str | None = Field(default=None, max_length=120)
    difficulty: int | None = Field(default=None, ge=1, le=5)
    question_count: int = Field(default=10, ge=1, le=50)
    is_timed: bool = False
    duration_minutes: int | None = Field(default=None, ge=1, le=180)
    adaptive: bool = False
    filter_mode: Literal["all", "incorrect", "unattempted"] = "all"


class SubmitAnswerRequest(BaseModel):
    question_id: uuid.UUID
    answer_payload: dict[str, Any] | None = None
    response_time_ms: int = Field(default=0, ge=0, le=3_600_000)
    marked_for_review: bool = False
    skipped: bool = False


class AnswerFeedbackOut(BaseModel):
    question_id: uuid.UUID
    saved: bool = True
    is_correct: bool | None = None
    marks_awarded: float | None = None
    correct_answer: dict[str, Any] | None = None
    explanation: str | None = None
    alternative_methods: list[str] = Field(default_factory=list)
    shortcut_methods: list[str] = Field(default_factory=list)
    mistake_type: str | None = None
    mistake_confidence: str | None = None
    mistake_note: str | None = None
    updated_proficiency: float | None = None
    next_recommended_difficulty: int | None = None


class SubmitSessionRequest(BaseModel):
    idempotency_key: str | None = Field(default=None, max_length=128)
    proctoring_session_id: uuid.UUID | None = None


class StartMockTestRequest(BaseModel):
    test_config_id: uuid.UUID | None = None
    company_pattern_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=200)
    test_type: Literal["full_length", "sectional", "topic", "difficulty", "company_style", "custom", "verified"] = "custom"
    category_ids: list[uuid.UUID] = Field(default_factory=list)
    topic_ids: list[uuid.UUID] = Field(default_factory=list)
    difficulty_min: int = Field(default=1, ge=1, le=5)
    difficulty_max: int = Field(default=5, ge=1, le=5)
    question_count: int = Field(default=15, ge=5, le=100)
    duration_minutes: int = Field(default=20, ge=5, le=180)
    positive_marks: float = Field(default=1.0, gt=0, le=10)
    negative_marks: float = Field(default=0.25, ge=0, le=5)
    requires_proctoring: bool = False
    is_verified_assessment: bool = False
    proctoring_session_id: uuid.UUID | None = None


class AptitudeSessionOut(BaseModel):
    id: uuid.UUID
    mode: str
    title: str
    status: str
    is_timed: bool
    duration_seconds: int | None = None
    positive_marks: float
    negative_marks: float
    requires_proctoring: bool
    is_verified_assessment: bool
    started_at: datetime
    expires_at: datetime | None = None
    submitted_at: datetime | None = None
    total_questions: int
    correct_count: int
    incorrect_count: int
    skipped_count: int
    raw_score: float
    max_score: float
    percentage: float
    total_time_ms: int
    verification_status: str
    integrity_review_status: str
    evidence_id: uuid.UUID | None = None
    category_breakdown: dict[str, Any] = Field(default_factory=dict)
    questions: list[AptitudeQuestionSafeOut] = Field(default_factory=list)
    review_questions: list[AptitudeQuestionReviewOut] = Field(default_factory=list)


class AptitudeTestConfigOut(AptitudeBase):
    id: uuid.UUID
    title: str
    description: str
    test_type: str
    duration_minutes: int
    total_questions: int
    positive_marks: float
    negative_marks: float
    requires_proctoring: bool
    is_verified_assessment: bool
    is_scheduled: bool
    scheduled_at: datetime | None = None
    passing_percentage: float


class AptitudeCompanyPatternOut(AptitudeBase):
    id: uuid.UUID
    slug: str
    company_name: str
    assessment_type: str
    section_distribution: list[dict[str, Any]] = Field(default_factory=list)
    difficulty_distribution: dict[str, int] = Field(default_factory=dict)
    total_questions: int
    duration_minutes: int
    positive_marks: float
    negative_marks: float
    pattern_source: str | None = None
    last_verified_at: datetime | None = None
    is_verified: bool
    is_enabled: bool


class BookmarkToggleRequest(BaseModel):
    note: str = Field(default="", max_length=255)


class QuestionReportRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=64)
    details: str = Field(default="", max_length=1000)


class RoadmapUpdateRequest(BaseModel):
    target_companies: list[str] = Field(default_factory=list, max_length=10)
    target_roles: list[str] = Field(default_factory=list, max_length=10)
    placement_date: date | None = None
    daily_study_minutes: int = Field(default=45, ge=15, le=480)


class TutorQueryRequest(BaseModel):
    question_id: uuid.UUID
    mode: Literal["hint", "step_by_step", "alternative", "shortcut", "concept", "followup"] = "hint"
    message: str = Field(default="", max_length=800)


class TutorMessageOut(BaseModel):
    mode: str
    content: str
    provider_used: str
    created_at: datetime


class RevisionReviewRequest(BaseModel):
    understood: bool | None = None
    recalled_correctly: bool | None = None
    response_time_ms: int = Field(default=0, ge=0, le=3_600_000)


class ArenaChallengeRequest(BaseModel):
    opponent_id: uuid.UUID
    category_id: uuid.UUID | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    question_count: int = Field(default=6, ge=3, le=15)
    duration_minutes: int = Field(default=8, ge=2, le=30)


class ArenaAnswerRequest(BaseModel):
    question_id: uuid.UUID
    answer_payload: dict[str, Any]
    response_time_ms: int = Field(default=0, ge=0, le=3_600_000)


class ArenaRoomCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category_id: uuid.UUID | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    question_count: int = Field(default=6, ge=3, le=15)
    duration_minutes: int = Field(default=8, ge=2, le=30)


class ArenaRoomJoinRequest(BaseModel):
    invite_code: str = Field(min_length=4, max_length=16)


class AdminQuestionCreateRequest(BaseModel):
    category_slug: str
    topic_slug: str
    subtopic: str = Field(default="General", max_length=120)
    difficulty: int = Field(ge=1, le=5)
    question_type: Literal["mcq", "multi_select", "numerical", "true_false"] = "mcq"
    prompt: str = Field(min_length=10, max_length=3000)
    code_snippet: str | None = Field(default=None, max_length=4000)
    code_language: str | None = Field(default=None, max_length=32)
    options: list[dict[str, Any]] = Field(default_factory=list)
    correct_answer: dict[str, Any]
    explanation: str = Field(default="", max_length=3000)
    shortcut_methods: list[str] = Field(default_factory=list)
    estimated_seconds: int = Field(default=60, ge=15, le=600)
    verified_for_proctored: bool = False


class AdminQuestionUpdateRequest(BaseModel):
    prompt: str | None = Field(default=None, min_length=10, max_length=3000)
    explanation: str | None = Field(default=None, max_length=3000)
    difficulty: int | None = Field(default=None, ge=1, le=5)
    status: Literal["draft", "pending_validation", "pending_review", "approved", "rejected", "archived"] | None = None
    verified_for_proctored: bool | None = None
    subtopic: str | None = Field(default=None, max_length=120)
    change_note: str = Field(default="", max_length=255)


class AdminLLMGenerateRequest(BaseModel):
    category_slug: str
    topic_slug: str
    difficulty: int = Field(default=3, ge=1, le=5)
    count: int = Field(default=3, ge=1, le=10)


class AdminCSVImportRequest(BaseModel):
    csv_text: str = Field(min_length=5, max_length=500_000)
    commit: bool = False


class AdminCompanyPatternUpdateRequest(BaseModel):
    is_verified: bool | None = None
    is_enabled: bool | None = None
    pattern_source: str | None = Field(default=None, max_length=500)
    total_questions: int | None = Field(default=None, ge=5, le=150)
    duration_minutes: int | None = Field(default=None, ge=5, le=240)
    positive_marks: float | None = Field(default=None, gt=0, le=10)
    negative_marks: float | None = Field(default=None, ge=0, le=5)
    section_distribution: list[dict[str, Any]] | None = None
    difficulty_distribution: dict[str, int] | None = None
