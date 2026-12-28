import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AptitudeWorkspace } from "./AptitudeWorkspace";
import { aptitudeApi } from "../../api/aptitudeService";

vi.mock("../../api/aptitudeService", () => ({
  aptitudeApi: {
    getCategories: vi.fn(),
    getDashboard: vi.fn(),
    listTestConfigs: vi.fn(),
    listCompanyPatterns: vi.fn(),
    getArenaOverview: vi.fn(),
    getAnalytics: vi.fn(),
    getRevisionQueue: vi.fn(),
  },
}));

describe("AptitudeWorkspace", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(aptitudeApi.getCategories).mockResolvedValue([
      {
        id: "cat-1",
        slug: "quantitative-aptitude",
        name: "Quantitative Aptitude",
        description: "Math",
        display_order: 1,
        approved_count: 50,
        topics: [
          { id: "top-1", category_id: "cat-1", slug: "percentages", name: "Percentages", subtopics: [], approved_count: 10 },
        ],
      },
    ]);
    vi.mocked(aptitudeApi.getDashboard).mockResolvedValue({
      has_activity: false,
      overall_proficiency: null,
      placement_readiness: {
        score: null,
        status: "insufficient_data",
        disclaimer: "Complete at least 5 practice questions.",
        factors: {},
      },
      overall_accuracy: null,
      avg_response_seconds: null,
      questions_attempted: 0,
      tests_completed: 0,
      current_streak: 0,
      longest_streak: 0,
      daily_challenge: null,
      recent_sessions: [],
      topic_proficiency: [],
      strongest_topics: [],
      weakest_topics: [],
      upcoming_tests: [],
      roadmap: {
        target_companies: [],
        target_roles: [],
        placement_date: null,
        daily_study_minutes: 45,
        recommended_topics: [],
        milestones: [],
      },
      revision_summary: { due_count: 0, bookmarks_count: 0 },
      verified_results: [],
    });
    vi.mocked(aptitudeApi.listTestConfigs).mockResolvedValue([]);
    vi.mocked(aptitudeApi.listCompanyPatterns).mockResolvedValue([
      {
        id: "pat-1",
        slug: "tcs",
        company_name: "TCS",
        assessment_type: "Company-Style Mock Test",
        total_questions: 30,
        duration_minutes: 45,
        positive_marks: 1,
        negative_marks: 0,
        is_verified: false,
        is_enabled: false,
      },
    ]);
    vi.mocked(aptitudeApi.getArenaOverview).mockResolvedValue({
      my_rating: { rating: 1200, peak_rating: 1200, is_ranked: false, placement_matches_played: 0, wins: 0, losses: 0, draws: 0, current_streak: 0 },
      leaderboard: [],
      tournaments: [],
      recent_matches: [],
      my_rooms: [],
    });
    vi.mocked(aptitudeApi.getAnalytics).mockResolvedValue({
      has_sufficient_data: false,
      correct_count: 0,
      incorrect_count: 0,
      skipped_count: 0,
      overall_accuracy: null,
      avg_solving_seconds: null,
      median_solving_seconds: null,
      percentile: null,
      cohort_size: 0,
      category_breakdown: [],
      difficulty_breakdown: [],
      topic_heatmap: [],
      weekly_trend: [],
      mistake_breakdown: [],
      speed_vs_accuracy: [],
      arena: { rating: 1200, is_ranked: false, wins: 0, losses: 0, draws: 0, matches_played: 0, rating_history: [] },
    });
    vi.mocked(aptitudeApi.getRevisionQueue).mockResolvedValue({ items: [], total: 0 });
  });

  it("renders all six internal tabs with Dashboard as default and honest empty states", async () => {
    render(<AptitudeWorkspace token="test-token" />);

    for (const label of ["Dashboard", "Practice", "Mock Tests", "Arena", "Analytics", "Revision"]) {
      expect(screen.getByRole("tab", { name: label })).toBeInTheDocument();
    }

    await waitFor(() => {
      expect(screen.getByText("Start your Aptitude Preparation")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: "Practice" }));
    expect(screen.getByText("Configure Topic-Wise Practice")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Mock Tests" }));
    await waitFor(() => {
      expect(screen.getByText("Company-Style Mock Test Registry")).toBeInTheDocument();
      expect(screen.getByText("Pending Verification")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: "Arena" }));
    await waitFor(() => {
      expect(screen.getByText("Ranked Matchmaking")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: "Analytics" }));
    await waitFor(() => {
      expect(screen.getByText(/Insufficient data for statistical trends/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("tab", { name: "Revision" }));
    await waitFor(() => {
      expect(screen.getByText(/No items in this revision filter yet/i)).toBeInTheDocument();
    });
  });
});
