import { request } from "./client";
import type {
  AdminQuestionReport,
  AdminQuestionRow,
  AdminQuestionSource,
  AptitudeAnalyticsData,
  AptitudeAnswerFeedback,
  AptitudeCategory,
  AptitudeCompanyPattern,
  AptitudeDashboardData,
  AptitudeRevisionItem,
  AptitudeSession,
  AptitudeTestConfig,
  ArenaMatchData,
  ArenaOverviewData,
  RecruiterVerifiedAptitude,
} from "./aptitudeTypes";

export const aptitudeApi = {
  getCategories: (token: string) =>
    request<AptitudeCategory[]>("/aptitude/categories", {}, token),

  getDashboard: (token: string) =>
    request<AptitudeDashboardData>("/aptitude/dashboard", {}, token),

  startDailyChallenge: (token: string) =>
    request<AptitudeSession>("/aptitude/daily-challenge/start", { method: "POST" }, token),

  startPractice: (
    payload: {
      category_id?: string | null;
      topic_id?: string | null;
      subtopic?: string | null;
      difficulty?: number | null;
      question_count: number;
      is_timed: boolean;
      duration_minutes?: number | null;
      adaptive: boolean;
      filter_mode: "all" | "incorrect" | "unattempted";
    },
    token: string,
  ) =>
    request<AptitudeSession>(
      "/aptitude/practice/start",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  listTestConfigs: (token: string) =>
    request<AptitudeTestConfig[]>("/aptitude/tests/configs", {}, token),

  listCompanyPatterns: (token: string) =>
    request<AptitudeCompanyPattern[]>("/aptitude/company-patterns", {}, token),

  startMockTest: (
    payload: {
      test_config_id?: string | null;
      company_pattern_id?: string | null;
      title?: string | null;
      test_type: string;
      category_ids?: string[];
      topic_ids?: string[];
      difficulty_min?: number;
      difficulty_max?: number;
      question_count?: number;
      duration_minutes?: number;
      positive_marks?: number;
      negative_marks?: number;
      requires_proctoring?: boolean;
      is_verified_assessment?: boolean;
      proctoring_session_id?: string | null;
    },
    token: string,
  ) =>
    request<AptitudeSession>(
      "/aptitude/tests/start",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  listSessions: (token: string) =>
    request<Array<Record<string, unknown>>>("/aptitude/sessions", {}, token),

  getSession: (sessionId: string, token: string) =>
    request<AptitudeSession>(`/aptitude/sessions/${sessionId}`, {}, token),

  submitAnswer: (
    sessionId: string,
    payload: {
      question_id: string;
      answer_payload?: Record<string, unknown> | null;
      response_time_ms: number;
      marked_for_review?: boolean;
      skipped?: boolean;
    },
    token: string,
  ) =>
    request<AptitudeAnswerFeedback>(
      `/aptitude/sessions/${sessionId}/answer`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  submitSession: (
    sessionId: string,
    payload: { idempotency_key?: string; proctoring_session_id?: string | null },
    token: string,
  ) =>
    request<AptitudeSession>(
      `/aptitude/sessions/${sessionId}/submit`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  toggleBookmark: (questionId: string, note: string, token: string) =>
    request<{ bookmarked: boolean }>(
      `/aptitude/questions/${questionId}/bookmark`,
      { method: "POST", body: JSON.stringify({ note }) },
      token,
    ),

  reportQuestion: (questionId: string, reason: string, details: string, token: string) =>
    request<{ id: string; status: string }>(
      `/aptitude/questions/${questionId}/report`,
      { method: "POST", body: JSON.stringify({ reason, details }) },
      token,
    ),

  getRevisionQueue: (filterBy: string, token: string) =>
    request<{ items: AptitudeRevisionItem[]; total: number }>(
      `/aptitude/revision?filter_by=${encodeURIComponent(filterBy)}`,
      {},
      token,
    ),

  updateRevisionItem: (
    questionId: string,
    payload: { understood?: boolean; recalled_correctly?: boolean; response_time_ms?: number },
    token: string,
  ) =>
    request<{ question_id: string; understood: boolean; interval_days: number; next_review_at: string }>(
      `/aptitude/revision/${questionId}`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  getAnalytics: (
    params: { category_id?: string; topic_id?: string; difficulty?: string; mode?: string; days?: string },
    token: string,
  ) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<AptitudeAnalyticsData>(`/aptitude/analytics${suffix}`, {}, token);
  },

  saveRoadmap: (
    payload: {
      target_companies: string[];
      target_roles: string[];
      placement_date?: string | null;
      daily_study_minutes: number;
    },
    token: string,
  ) =>
    request<AptitudeDashboardData["roadmap"]>(
      "/aptitude/roadmap",
      { method: "PUT", body: JSON.stringify(payload) },
      token,
    ),

  askTutor: (
    payload: {
      question_id: string;
      mode: "hint" | "step_by_step" | "alternative" | "shortcut" | "concept" | "followup";
      message?: string;
    },
    token: string,
  ) =>
    request<{ mode: string; content: string; provider_used: string; created_at: string }>(
      "/aptitude/tutor",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  // Arena
  getArenaOverview: (token: string) =>
    request<ArenaOverviewData>("/aptitude/arena/overview", {}, token),

  createArenaChallenge: (
    payload: { opponent_id: string; category_id?: string | null; difficulty?: number | null; question_count?: number; duration_minutes?: number },
    token: string,
  ) =>
    request<ArenaMatchData>(
      "/aptitude/arena/challenge",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  respondArenaChallenge: (matchId: string, accept: boolean, token: string) =>
    request<ArenaMatchData>(
      `/aptitude/arena/matches/${matchId}/respond?accept=${accept}`,
      { method: "POST" },
      token,
    ),

  joinMatchmaking: (categoryId: string | null, token: string) => {
    const qs = categoryId ? `?category_id=${encodeURIComponent(categoryId)}` : "";
    return request<{ status: string; rating: number; timeout_seconds?: number; match: ArenaMatchData | null }>(
      `/aptitude/arena/matchmaking/join${qs}`,
      { method: "POST" },
      token,
    );
  },

  getArenaMatch: (matchId: string, token: string) =>
    request<ArenaMatchData>(`/aptitude/arena/matches/${matchId}`, {}, token),

  submitArenaAnswer: (
    matchId: string,
    payload: { question_id: string; answer_payload: Record<string, unknown>; response_time_ms: number },
    token: string,
  ) =>
    request<{ question_id: string; is_correct: boolean; points_awarded: number; total_score: number; match_status: string }>(
      `/aptitude/arena/matches/${matchId}/answer`,
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  registerTournament: (tournamentId: string, token: string) =>
    request<{ registered: boolean; match_id: string | null }>(
      `/aptitude/arena/tournaments/${tournamentId}/register`,
      { method: "POST" },
      token,
    ),

  createRoom: (
    payload: { name: string; category_id?: string | null; difficulty?: number | null; question_count?: number; duration_minutes?: number },
    token: string,
  ) =>
    request<{ id: string; invite_code: string; name: string; status: string }>(
      "/aptitude/arena/rooms",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  joinRoom: (inviteCode: string, token: string) =>
    request<{ id: string; invite_code: string; name: string; status: string; match_id: string | null }>(
      "/aptitude/arena/rooms/join",
      { method: "POST", body: JSON.stringify({ invite_code: inviteCode }) },
      token,
    ),

  startRoom: (roomId: string, token: string) =>
    request<ArenaMatchData>(`/aptitude/arena/rooms/${roomId}/start`, { method: "POST" }, token),

  // Recruiter verified evidence
  getRecruiterVerified: (studentId: string, token: string) =>
    request<RecruiterVerifiedAptitude>(`/aptitude/recruiter/candidates/${studentId}/verified`, {}, token),

  // Faculty / Admin Question Bank Management
  adminListQuestions: (params: { status_filter?: string; category_id?: string }, token: string) => {
    const qs = new URLSearchParams();
    if (params.status_filter) qs.set("status_filter", params.status_filter);
    if (params.category_id) qs.set("category_id", params.category_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<{ items: AdminQuestionRow[]; total: number }>(`/aptitude/admin/questions${suffix}`, {}, token);
  },

  adminUpdateQuestion: (
    questionId: string,
    payload: { status?: string; verified_for_proctored?: boolean; change_note?: string },
    token: string,
  ) =>
    request<{ id: string; status: string; version: number }>(
      `/aptitude/admin/questions/${questionId}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      token,
    ),

  adminImportCsv: (csvText: string, commit: boolean, token: string) =>
    request<{ committed: boolean; preview: Array<Record<string, unknown>>; created: number; duplicates: number; rejected: number }>(
      "/aptitude/admin/questions/import-csv",
      { method: "POST", body: JSON.stringify({ csv_text: csvText, commit }) },
      token,
    ),

  adminGenerateLlm: (
    payload: { category_slug: string; topic_slug: string; difficulty: number; count: number },
    token: string,
  ) =>
    request<{ job_id: string; status: string; created_count: number; duplicate_count: number; rejected_count: number; error_message: string | null }>(
      "/aptitude/admin/questions/generate-llm",
      { method: "POST", body: JSON.stringify(payload) },
      token,
    ),

  adminReplenish: (count: number, token: string) =>
    request<{ job_id: string; created: number; duplicates: number; rejected: number }>(
      `/aptitude/admin/questions/replenish?count=${count}`,
      { method: "POST" },
      token,
    ),

  adminListSources: (token: string) =>
    request<AdminQuestionSource[]>("/aptitude/admin/sources", {}, token),

  adminListReports: (token: string) =>
    request<AdminQuestionReport[]>("/aptitude/admin/reports", {}, token),

  adminGetStats: (token: string) =>
    request<{
      total_questions: number;
      approved_questions: number;
      target_questions: number;
      category_target: number;
      topics_covered: number;
      total_topics: number;
      by_category: Array<{ name: string; slug: string; approved: number; target: number }>;
      by_difficulty: Array<{ difficulty: number; count: number }>;
      by_source: Array<{ slug: string; name: string; is_enabled: boolean; count: number }>;
      by_status: Record<string, number>;
    }>("/aptitude/admin/stats", {}, token),

  adminToggleSource: (sourceId: string, isEnabled: boolean, token: string) =>
    request<{ id: string; slug: string; is_enabled: boolean }>(
      `/aptitude/admin/sources/${sourceId}/toggle?is_enabled=${isEnabled}`,
      { method: "POST" },
      token,
    ),

  adminGetQuestionVersions: (questionId: string, token: string) =>
    request<Array<{ id: string; version: number; change_note: string; created_at: string }>>(
      `/aptitude/admin/questions/${questionId}/versions`,
      {},
      token,
    ),

  adminUpdateCompanyPattern: (
    patternId: string,
    payload: { is_verified?: boolean; is_enabled?: boolean; pattern_source?: string },
    token: string,
  ) =>
    request<AptitudeCompanyPattern>(
      `/aptitude/admin/company-patterns/${patternId}`,
      { method: "PATCH", body: JSON.stringify(payload) },
      token,
    ),
};
