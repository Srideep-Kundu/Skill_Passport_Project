export type AptitudeTabId =
  | "dashboard"
  | "practice"
  | "mock_tests"
  | "arena"
  | "analytics"
  | "revision";

export interface AptitudeTopic {
  id: string;
  category_id: string;
  slug: string;
  name: string;
  subtopics: string[];
  approved_count: number;
}

export interface AptitudeCategory {
  id: string;
  slug: string;
  name: string;
  description: string;
  display_order: number;
  approved_count: number;
  topics: AptitudeTopic[];
}

export interface AptitudeChartSpec {
  chart_type: "bar" | "line" | "pie" | "table";
  title: string;
  x_key: string;
  series: Array<{ key: string; label: string }>;
  data: Array<Record<string, string | number>>;
}

export interface AptitudeOptionSafe {
  option_key: string;
  label: string;
}

export interface AptitudeQuestionSafe {
  id: string;
  category_id: string;
  category_name: string;
  topic_id: string;
  topic_name: string;
  subtopic?: string | null;
  difficulty: number;
  difficulty_label: string;
  question_type: "mcq" | "multi_select" | "numerical" | "true_false";
  prompt: string;
  code_snippet?: string | null;
  code_language?: string | null;
  chart_spec?: AptitudeChartSpec | null;
  estimated_seconds: number;
  section_name?: string | null;
  options: AptitudeOptionSafe[];
  is_bookmarked: boolean;
  saved_answer?: Record<string, unknown> | null;
  marked_for_review: boolean;
  skipped: boolean;
}

export interface AptitudeQuestionReview extends AptitudeQuestionSafe {
  correct_answer: Record<string, unknown>;
  explanation: string;
  alternative_methods: string[];
  shortcut_methods: string[];
  concept_tags: string[];
  license_name: string;
  attribution_text: string;
  is_correct?: boolean | null;
  marks_awarded: number;
  response_time_ms: number;
  mistake_type?: string | null;
  mistake_confidence?: string | null;
  mistake_note?: string | null;
}

export interface AptitudeSession {
  id: string;
  mode: string;
  title: string;
  status: string;
  is_timed: boolean;
  duration_seconds?: number | null;
  positive_marks: number;
  negative_marks: number;
  requires_proctoring: boolean;
  is_verified_assessment: boolean;
  started_at: string;
  expires_at?: string | null;
  submitted_at?: string | null;
  total_questions: number;
  correct_count: number;
  incorrect_count: number;
  skipped_count: number;
  raw_score: number;
  max_score: number;
  percentage: number;
  total_time_ms: number;
  verification_status: string;
  integrity_review_status: string;
  evidence_id?: string | null;
  category_breakdown: Record<string, { correct: number; total: number; percentage: number }>;
  questions: AptitudeQuestionSafe[];
  review_questions: AptitudeQuestionReview[];
}

export interface AptitudeAnswerFeedback {
  question_id: string;
  saved: boolean;
  is_correct?: boolean | null;
  marks_awarded?: number | null;
  correct_answer?: Record<string, unknown> | null;
  explanation?: string | null;
  alternative_methods: string[];
  shortcut_methods: string[];
  mistake_type?: string | null;
  mistake_confidence?: string | null;
  mistake_note?: string | null;
  updated_proficiency?: number | null;
  next_recommended_difficulty?: number | null;
}

export interface AptitudeTestConfig {
  id: string;
  title: string;
  description: string;
  test_type: string;
  duration_minutes: number;
  total_questions: number;
  positive_marks: number;
  negative_marks: number;
  requires_proctoring: boolean;
  is_verified_assessment: boolean;
  is_scheduled: boolean;
  scheduled_at?: string | null;
  passing_percentage: number;
}

export interface AptitudeCompanyPattern {
  id: string;
  slug: string;
  company_name: string;
  assessment_type: string;
  total_questions: number;
  duration_minutes: number;
  positive_marks: number;
  negative_marks: number;
  pattern_source?: string | null;
  last_verified_at?: string | null;
  is_verified: boolean;
  is_enabled: boolean;
}

export interface AptitudeDashboardData {
  has_activity: boolean;
  overall_proficiency: number | null;
  placement_readiness: {
    score: number | null;
    status: string;
    disclaimer: string;
    factors: Record<string, { value: number; weight: number }>;
  };
  overall_accuracy: number | null;
  avg_response_seconds: number | null;
  questions_attempted: number;
  tests_completed: number;
  current_streak: number;
  longest_streak: number;
  daily_challenge: {
    challenge_date: string;
    question_id: string;
    category_name: string;
    topic_name: string;
    difficulty: number;
    bonus_xp: number;
  } | null;
  recent_sessions: Array<{
    id: string;
    mode: string;
    title: string;
    status: string;
    percentage: number;
    raw_score: number;
    max_score: number;
    verification_status: string;
    started_at: string;
  }>;
  topic_proficiency: Array<{
    topic_id: string;
    topic_name: string;
    category_name: string;
    proficiency: number;
    attempts: number;
    accuracy: number;
    current_difficulty: number;
  }>;
  strongest_topics: Array<{ topic_id: string; topic_name: string; proficiency: number; accuracy: number }>;
  weakest_topics: Array<{ topic_id: string; topic_name: string; proficiency: number; accuracy: number }>;
  upcoming_tests: Array<{ id: string; title: string; test_type: string; duration_minutes: number; total_questions: number }>;
  roadmap: {
    target_companies: string[];
    target_roles: string[];
    placement_date: string | null;
    daily_study_minutes: number;
    recommended_topics: Array<{
      topic_id: string;
      topic_name: string;
      category_name: string;
      proficiency: number | null;
      attempts: number;
      recommended_daily_questions: number;
    }>;
    milestones: Array<{ week: number; goal: string; daily_target: number }>;
  };
  revision_summary: { due_count: number; bookmarks_count: number };
  verified_results: Array<{
    session_id: string;
    title: string;
    percentage: number;
    verification_status: string;
    integrity_review_status: string;
    evidence_id: string | null;
    submitted_at: string | null;
  }>;
}

export interface AptitudeAnalyticsData {
  has_sufficient_data: boolean;
  correct_count: number;
  incorrect_count: number;
  skipped_count: number;
  overall_accuracy: number | null;
  avg_solving_seconds: number | null;
  median_solving_seconds: number | null;
  percentile: number | null;
  cohort_size: number;
  category_breakdown: Array<{ name: string; accuracy: number; total: number; correct: number }>;
  difficulty_breakdown: Array<{ difficulty: number; accuracy: number; avg_seconds: number; total: number }>;
  topic_heatmap: Array<{ topic: string; accuracy: number; avg_seconds: number; total: number }>;
  weekly_trend: Array<{ week: string; accuracy: number; attempts: number }>;
  mistake_breakdown: Array<{ type: string; count: number }>;
  speed_vs_accuracy: Array<{ topic: string; time_seconds: number; correct: number; difficulty: number }>;
  arena: {
    rating: number;
    is_ranked: boolean;
    wins: number;
    losses: number;
    draws: number;
    matches_played: number;
    rating_history: Array<{ rating: number; delta: number; created_at: string }>;
  };
}

export interface AptitudeRevisionItem {
  question_id: string;
  topic_id: string;
  category_name: string;
  topic_name: string;
  difficulty: number;
  difficulty_label: string;
  prompt: string;
  explanation: string;
  reason: string;
  interval_days: number;
  repetitions: number;
  priority_score: number;
  understood: boolean;
  is_bookmarked: boolean;
  next_review_at: string;
}

export interface ArenaOverviewData {
  my_rating: {
    rating: number;
    peak_rating: number;
    is_ranked: boolean;
    placement_matches_played: number;
    wins: number;
    losses: number;
    draws: number;
    current_streak: number;
  };
  leaderboard: Array<{
    rank: number;
    student_id: string;
    full_name: string;
    rating: number;
    is_ranked: boolean;
    wins: number;
    losses: number;
  }>;
  tournaments: Array<{
    id: string;
    title: string;
    description: string;
    question_count: number;
    duration_minutes: number;
    starts_at: string;
    ends_at: string;
    status: string;
    is_registered: boolean;
  }>;
  recent_matches: Array<{
    id: string;
    mode: string;
    status: string;
    winner_id: string | null;
    created_at: string;
  }>;
  my_rooms: Array<{
    id: string;
    invite_code: string;
    name: string;
    status: string;
    host_id: string;
    member_count: number;
    match_id: string | null;
  }>;
}

export interface ArenaMatchData {
  id: string;
  mode: string;
  status: string;
  duration_seconds: number;
  started_at: string | null;
  ends_at: string | null;
  winner_id: string | null;
  viewer_id: string;
  participants: Array<{
    student_id: string;
    full_name: string;
    invite_status: string;
    score: number;
    correct_count: number;
    answered_count: number;
    total_time_ms: number;
    rating_before: number | null;
    rating_after: number | null;
  }>;
  questions: AptitudeQuestionSafe[];
}

export interface RecruiterVerifiedAptitude {
  student_id: string;
  consent_granted: boolean;
  verified_assessments: Array<{
    assessment_id: string;
    title: string;
    date: string | null;
    raw_score: number;
    max_score: number;
    percentage: number;
    duration_seconds: number;
    category_breakdown: Record<string, { correct: number; total: number; percentage: number }>;
    verification_status: string;
    evidence_id: string | null;
    provenance: string;
  }>;
}

export interface AdminQuestionRow {
  id: string;
  category_name: string;
  topic_name: string;
  difficulty: number;
  question_type: string;
  status: string;
  prompt: string;
  license_name: string;
  verified_for_proctored: boolean;
  usage_count: number;
  accuracy: number | null;
  version: number;
  generation_method: string;
}

export interface AdminQuestionSource {
  id: string;
  slug: string;
  name: string;
  source_type: string;
  license_name: string;
  attribution_text: string;
  is_enabled: boolean;
  target_weight_pct: number;
  consecutive_failures: number;
  last_synced_at: string | null;
}

export interface AdminQuestionReport {
  id: string;
  question_id: string;
  reason: string;
  details: string;
  status: string;
  created_at: string;
}
