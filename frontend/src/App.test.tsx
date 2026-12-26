import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { AuthProvider } from "./auth/AuthContext";
import { LocalizationProvider } from "./localization/LocalizationProvider";
import { ThemeProvider } from "./theme/ThemeContext";
import { api } from "./api";

function renderAppWithSession(role: "student" | "recruiter", initialPath: string) {
  window.history.replaceState({}, "", initialPath);
  sessionStorage.setItem(
    "skill-passport.session",
    JSON.stringify({
      access_token: "test-token",
      token_type: "bearer",
      role,
      email: role === "student" ? "maya.rivera@university.edu" : "recruiter@acme.test",
    })
  );

  return render(
    <ThemeProvider>
      <AuthProvider>
        <LocalizationProvider>
          <App />
        </LocalizationProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}

describe("App student portal routing and isolation", () => {
  beforeEach(() => {
    vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response("{}", { status: 200, headers: { "Content-Type": "application/json" } })
    );
    vi.spyOn(api, "getMe").mockResolvedValue({
      id: "s-1",
      email: "maya.rivera@university.edu",
      role: "student",
      preferred_locale: "en",
      full_name: "Maya Rivera",
      university: "Polytechnic",
      graduation_year: 2027,
      profile_picture_url: null,
    });
    vi.spyOn(api, "getPreferences").mockResolvedValue({ preferred_locale: "en" });
    vi.spyOn(api, "getStudentAchievements").mockResolvedValue([]);
    vi.spyOn(api, "automationPolicies").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "passport").mockResolvedValue({ skills: [], evidence: [] });
    vi.spyOn(api, "studentMatches").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "recruiterEvidenceConsent").mockResolvedValue({ recruiter_evidence_consent: false });
    vi.spyOn(api, "candidateProfile").mockResolvedValue({
      student_id: "s-1",
      skills: [],
      active_resume: null,
      github_identity_status: "not_linked",
      profile_completeness: {
        has_active_resume: false,
        has_project_evidence: false,
        has_verified_evidence: false,
        has_evidence_backed_skills: false,
        has_github_identity: false,
      },
    });
    vi.spyOn(api, "applications").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "automationReviewQueue").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "jobDiscoveries").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "evidences").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "getCareerGoals").mockResolvedValue({
      target_roles: ["Full Stack Developer"],
      target_skills: ["Python"],
      ambition_level: "intermediate",
    });
    vi.spyOn(api, "getCareerGuidance").mockResolvedValue({
      target_role: "Full Stack Developer",
      target_role_readiness: 0.5,
      ready_roles: [],
      next_step_roles: [],
      top_skill_priorities: [],
      aligning_industry_sectors: [],
      learning_action_plan: [],
    });
    vi.spyOn(api, "getSkillGapAnalysis").mockResolvedValue({
      target_role: "Full Stack Developer",
      overall_readiness_score: 0.5,
      matched_skills_count: 1,
      missing_skills_count: 1,
      gap_items: [],
      top_recommended_courses: [],
    });
  });

  afterEach(() => {
    sessionStorage.clear();
    vi.restoreAllMocks();
    window.history.replaceState({}, "", "/");
  });

  it("redirects legacy /passport URL to /overview and omits search bar for student", async () => {
    renderAppWithSession("student", "/passport");

    await waitFor(() => {
      expect(window.location.pathname).toBe("/overview");
    });

    expect(screen.queryByText(/Search/i)).not.toBeInTheDocument();
    const primaryNav = screen.getByRole("navigation", { name: "Primary student navigation" });
    expect(within(primaryNav).getByRole("button", { name: "Overview" })).toHaveAttribute("aria-current", "page");
  });

  it("redirects /upskill to first secondary tab, updates URL on tab clicks, and supports browser back/forward", async () => {
    renderAppWithSession("student", "/upskill");

    await waitFor(() => {
      expect(window.location.pathname).toBe("/upskill/skill-gaps-goals");
    });

    const header = screen.getByRole("banner");
    const secondaryNav = screen.getByRole("navigation", { name: "Upskill secondary navigation" });
    expect(header.contains(secondaryNav)).toBe(false);
    fireEvent.click(within(secondaryNav).getByRole("button", { name: "Aptitude" }));

    expect(window.location.pathname).toBe("/upskill/aptitude");
    await waitFor(
      () => {
        expect(screen.getByTestId("blank-feature-upskill_aptitude")).toBeInTheDocument();
      },
      { timeout: 3000 }
    );

    // Simulate browser back navigation to /upskill/skill-gaps-goals
    await act(async () => {
      window.history.replaceState({}, "", "/upskill/skill-gaps-goals");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });

    expect(window.location.pathname).toBe("/upskill/skill-gaps-goals");
    expect(
      within(screen.getByRole("navigation", { name: "Upskill secondary navigation" })).getByRole("button", {
        name: "Skill Gaps & Goals",
      })
    ).toHaveAttribute("aria-current", "page");
  });

  it("renders redesigned Recruiter Portal two-level navigation, redirects /insights, and opens RecruiterProfileModal", async () => {
    vi.spyOn(api, "getMe").mockResolvedValue({
      id: "r-1",
      email: "recruiter@acme.test",
      role: "recruiter",
      preferred_locale: "en",
      full_name: "Jordan Blake",
      company_name: "Acme Labs",
      profile_picture_url: null,
    });
    vi.spyOn(api, "internships").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
    });
    vi.spyOn(api, "getRecruiterAnalytics").mockResolvedValue({
      company_name: "Acme Labs",
      active_postings: 2,
      total_applicants: 10,
      shortlisted_candidates: 4,
      interviews_scheduled: 2,
      offers_extended: 1,
      offers_accepted: 0,
      top_demanded_skills: [],
      most_common_applicant_gaps: [],
      recruitment_funnel: [],
    });

    renderAppWithSession("recruiter", "/insights");

    await waitFor(() => {
      expect(window.location.pathname).toBe("/insights/evidence-graph");
    });

    expect(screen.queryByText(/Search/i)).not.toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Hi, Jordan Blake")).toBeInTheDocument();
    });

    const primaryNav = screen.getByRole("navigation", { name: "Primary recruiter navigation" });
    expect(within(primaryNav).getAllByRole("button").map((b) => b.textContent?.trim())).toEqual([
      "Overview",
      "Talent Programs",
      "Insights",
      "Hiring Hub",
    ]);

    const header = screen.getByRole("banner");
    const secondaryNav = screen.getByRole("navigation", { name: "Insights secondary navigation" });
    expect(header.contains(secondaryNav)).toBe(false);
    expect(within(secondaryNav).getAllByRole("button").map((b) => b.textContent?.trim())).toEqual([
      "Evidence Graph",
      "Talent Discovery",
      "Candidate Comparison",
      "Explainable Matching",
      "Skill Intelligence",
    ]);

    fireEvent.click(within(primaryNav).getByRole("button", { name: "Hiring Hub" }));
    expect(window.location.pathname).toBe("/hiring-hub/candidate-applications");

    fireEvent.click(screen.getByRole("button", { name: "Recruiter profile menu" }));
    const menu = screen.getByRole("menu", { name: "Recruiter profile options" });
    fireEvent.click(within(menu).getByRole("menuitem", { name: "Organization" }));

    const dialog = await screen.findByRole("dialog", { name: "Recruiter profile workspace" });
    expect(window.location.pathname).toBe("/hiring-hub/candidate-applications");
    expect(within(dialog).getByLabelText(/Company \/ Organization Name/i)).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "Close profile modal" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Recruiter profile workspace" })).not.toBeInTheDocument();
    });
  });

  it("opens StudentProfileModal dynamically on dropdown selection without changing underlying dashboard URL", async () => {
    renderAppWithSession("student", "/overview");

    await waitFor(() => {
      expect(screen.getByText("Hi, Maya Rivera")).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Student profile menu" })).toHaveTextContent("MR");

    fireEvent.click(screen.getByRole("button", { name: "Student profile menu" }));
    const menu = screen.getByRole("menu", { name: "Student profile options" });
    fireEvent.click(within(menu).getByRole("menuitem", { name: "Settings" }));

    const dialog = await screen.findByRole("dialog", { name: "Student profile workspace" });
    expect(window.location.pathname).toBe("/overview");
    expect(within(dialog).getByLabelText("Select interface language")).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "Close profile modal" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Student profile workspace" })).not.toBeInTheDocument();
    });
    expect(window.location.pathname).toBe("/overview");
  });
});
