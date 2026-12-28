import { expect, test } from "@playwright/test";

function makeFakeJwt(role: "student" | "academician" | "recruiter"): string {
  const header = Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })).toString("base64url");
  const payload = Buffer.from(
    JSON.stringify({
      sub: "00000000-0000-0000-0000-000000000001",
      role,
      purpose: "access",
      exp: Math.floor(Date.now() / 1000) + 3600,
    }),
  ).toString("base64url");
  return `${header}.${payload}.sig`;
}

async function mockCommonApi(page: import("@playwright/test").Page) {
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/categories/, (route) =>
    route.fulfill({
      json: [
        {
          id: "cat-1",
          slug: "quantitative-aptitude",
          name: "Quantitative Aptitude",
          description: "Math",
          display_order: 1,
          approved_count: 100,
          topics: [
            { id: "top-1", category_id: "cat-1", slug: "percentages", name: "Percentages", subtopics: [], approved_count: 25 },
          ],
        },
      ],
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/dashboard/, (route) =>
    route.fulfill({
      json: {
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
      },
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/tests\/configs/, (route) =>
    route.fulfill({
      json: [
        {
          id: "cfg-1",
          title: "Placement Readiness Full-Length Mock",
          description: "Balanced timed assessment.",
          test_type: "full_length",
          duration_minutes: 30,
          total_questions: 25,
          positive_marks: 1,
          negative_marks: 0.25,
          requires_proctoring: false,
          is_verified_assessment: false,
          is_scheduled: false,
          passing_percentage: 60,
        },
      ],
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/company-patterns/, (route) =>
    route.fulfill({
      json: [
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
      ],
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/arena\/overview/, (route) =>
    route.fulfill({
      json: {
        my_rating: { rating: 1200, peak_rating: 1200, is_ranked: false, placement_matches_played: 0, wins: 0, losses: 0, draws: 0, current_streak: 0 },
        leaderboard: [],
        tournaments: [],
        recent_matches: [],
        my_rooms: [],
      },
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/analytics/, (route) =>
    route.fulfill({
      json: {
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
      },
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/revision/, (route) => route.fulfill({ json: { items: [], total: 0 } }));
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/practice\/start/, (route) =>
    route.fulfill({
      json: {
        id: "sess-1",
        mode: "practice",
        title: "Topic Practice Session",
        status: "in_progress",
        is_timed: false,
        positive_marks: 1,
        negative_marks: 0,
        requires_proctoring: false,
        is_verified_assessment: false,
        started_at: new Date().toISOString(),
        total_questions: 1,
        correct_count: 0,
        incorrect_count: 0,
        skipped_count: 0,
        raw_score: 0,
        max_score: 1,
        percentage: 0,
        total_time_ms: 0,
        verification_status: "unverified",
        integrity_review_status: "not_required",
        category_breakdown: {},
        questions: [
          {
            id: "q-1",
            category_id: "cat-1",
            category_name: "Quantitative Aptitude",
            topic_id: "top-1",
            topic_name: "Percentages",
            difficulty: 2,
            difficulty_label: "Easy",
            question_type: "mcq",
            prompt: "What is 25% of 200?",
            estimated_seconds: 30,
            options: [
              { option_key: "A", label: "40" },
              { option_key: "B", label: "50" },
              { option_key: "C", label: "60" },
              { option_key: "D", label: "75" },
            ],
            is_bookmarked: false,
            marked_for_review: false,
            skipped: false,
          },
        ],
        review_questions: [],
      },
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/sessions\/sess-1\/answer/, (route) =>
    route.fulfill({
      json: {
        question_id: "q-1",
        saved: true,
        is_correct: true,
        marks_awarded: 1,
        correct_answer: { key: "B", value: "50" },
        explanation: "25% of 200 = (25/100) × 200 = 50.",
        alternative_methods: [],
        shortcut_methods: ["Divide by 4."],
        updated_proficiency: 56.5,
        next_recommended_difficulty: 2,
      },
    }),
  );
}

function setSessionScript(role: "student" | "academician" | "recruiter", email: string) {
  return {
    token: makeFakeJwt(role),
    role,
    email,
  };
}

test("student navigates all 6 Aptitude tabs, practices with feedback, checks mock tests, Arena, Analytics, Revision, theme, and mobile", async ({ page }) => {
  await page.addInitScript((session) => {
    sessionStorage.setItem(
      "skill-passport.session",
      JSON.stringify({
        access_token: session.token,
        token_type: "bearer",
        role: session.role,
        email: session.email,
      }),
    );
  }, setSessionScript("student", "student@example.com"));

  // Catch-all registered first (Playwright evaluates routes LIFO) so unmocked API calls
  // do not hit the live backend with a synthetic JWT and trigger a 401 auto-logout.
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\//, (route) =>
    route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 20, skills: [], unread_count: 0 } }),
  );
  await mockCommonApi(page);

  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/auth\/me/, (route) =>
    route.fulfill({
      json: {
        id: "00000000-0000-0000-0000-000000000001",
        email: "student@example.com",
        role: "student",
        full_name: "Maya Rivera",
        preferred_locale: "en",
      },
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/students\/me\//, (route) => route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 20, skills: [], recruiter_evidence_consent: false } }));
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/internships/, (route) => route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 20 } }));
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/applications/, (route) => route.fulfill({ json: [] }));
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/job-discoveries/, (route) => route.fulfill({ json: { items: [] } }));
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/automation-queue/, (route) => route.fulfill({ json: [] }));
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/social\//, (route) => route.fulfill({ json: { items: [], unread_count: 0, total: 0 } }));

  await page.goto("/upskill/aptitude");
  await expect(page.getByTestId("aptitude-workspace")).toBeVisible({ timeout: 10000 });
  await expect(page.getByText("Start your Aptitude Preparation")).toBeVisible();

  // Practice flow + immediate explanation
  await page.getByRole("tab", { name: "Practice" }).click();
  await page.getByRole("button", { name: "Start Practice Session" }).click();
  await expect(page.getByText("What is 25% of 200?")).toBeVisible();
  await page.getByRole("button", { name: /B\s*50/ }).click();
  await page.getByRole("button", { name: "Submit Answer" }).click();
  await expect(page.getByText("Correct!")).toBeVisible();
  await expect(page.getByText(/25% of 200 =/)).toBeVisible();

  // Mock Tests (company registry disabled pending verification)
  await page.getByRole("tab", { name: "Mock Tests" }).click();
  await expect(page.getByText("Placement Readiness Full-Length Mock")).toBeVisible();
  await expect(page.getByText("Pending Verification")).toBeVisible();

  // Arena, Analytics, Revision tabs
  await page.getByRole("tab", { name: "Arena" }).click();
  await expect(page.getByText("Ranked Matchmaking")).toBeVisible();

  await page.getByRole("tab", { name: "Analytics" }).click();
  await expect(page.getByText(/Insufficient data for statistical trends/i)).toBeVisible();

  await page.getByRole("tab", { name: "Revision" }).click();
  await expect(page.getByText(/No items in this revision filter yet/i)).toBeVisible();

  // Light / Dark theme toggle
  const themeBtn = page.getByRole("button", { name: /Switch to (light|dark) mode/i });
  await themeBtn.click();
  await expect(page.getByTestId("aptitude-workspace")).toBeVisible();

  // Mobile responsive check
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByTestId("aptitude-workspace")).toBeVisible();
});

test("recruiter can inspect consent-gated verified aptitude panel", async ({ page }) => {
  await page.addInitScript((session) => {
    sessionStorage.setItem(
      "skill-passport.session",
      JSON.stringify({
        access_token: session.token,
        token_type: "bearer",
        role: session.role,
        email: session.email,
      }),
    );
  }, setSessionScript("recruiter", "recruiter@example.com"));

  // Catch-all registered first so unmocked recruiter API calls don't trigger 401 logout.
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\//, (route) =>
    route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 20 } }),
  );

  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/auth\/me/, (route) =>
    route.fulfill({
      json: {
        id: "00000000-0000-0000-0000-000000000002",
        email: "recruiter@example.com",
        role: "recruiter",
        full_name: "Alex Hiring",
        preferred_locale: "en",
      },
    }),
  );
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/internships/, (route) => route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 20 } }));
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/recruiters\//, (route) => route.fulfill({ json: { items: [], total: 0 } }));
  await page.route(/^http:\/\/(localhost|127\.0\.0\.1):8000\/aptitude\/recruiter\/candidates\/00000000-0000-0000-0000-000000000001\/verified/, (route) =>
    route.fulfill({
      json: {
        student_id: "00000000-0000-0000-0000-000000000001",
        consent_granted: true,
        verified_assessments: [
          {
            assessment_id: "ass-1",
            title: "Verified Placement Aptitude",
            completed_at: new Date().toISOString(),
            raw_score: 18,
            max_score: 20,
            percentage: 90,
            verification_status: "verified",
            provenance: "verified_proctored_aptitude",
            duration_seconds: 1200,
            evidence_id: "ev-1",
            category_breakdown: { "Quantitative Aptitude": { correct: 9, total: 10 } },
          },
        ],
      },
    }),
  );

  await page.goto("/insights/evidence-graph");
  await expect(page.getByTestId("recruiter-verified-aptitude")).toBeVisible({ timeout: 10000 });
  await page.getByPlaceholder("Candidate Student UUID").fill("00000000-0000-0000-0000-000000000001");
  await page.getByRole("button", { name: "Lookup Verified Evidence" }).click();
  await expect(page.getByText("Verified Placement Aptitude")).toBeVisible();
  await expect(page.getByText("90% (18/20)")).toBeVisible();
});
