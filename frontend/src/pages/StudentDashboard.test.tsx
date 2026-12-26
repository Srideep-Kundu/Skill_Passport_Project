import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import { AuthProvider } from "../auth/AuthContext";
import { ThemeProvider } from "../theme/ThemeContext";
import { StudentDashboard } from "./StudentDashboard";

describe("StudentDashboard reorganized views", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  function mockDashboardApis() {
    vi.spyOn(api, "passport").mockResolvedValue({
      skills: [
        {
          id: "ss-1",
          skill_id: "py",
          canonical_name: "Python",
          extraction_confidence: 0.9,
          verification_tier: "verified",
          source_evidence_id: "ev-1",
          evidence_span: "Built FastAPI service",
        },
      ],
      evidence: [],
    });
    vi.spyOn(api, "studentMatches").mockResolvedValue({
      items: [
        {
          id: "m-1",
          student_id: "s-1",
          internship_id: "int-1",
          internship_title: "Backend Intern",
          deterministic_score: 0.85,
          semantic_score: 0.1,
          verification_bonus: 0.05,
          final_score: 0.88,
          is_stale: false,
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
    });
    vi.spyOn(api, "recruiterEvidenceConsent").mockResolvedValue({ recruiter_evidence_consent: false });
    vi.spyOn(api, "candidateProfile").mockResolvedValue({
      student_id: "s-1",
      skills: [
        {
          skill_id: "py",
          canonical_name: "Python",
          category: "Language",
          supports: [],
          supporting_evidence_count: 1,
          independent_evidence_count: 1,
          source_types: ["project"],
          source_diversity: 1,
          highest_verification_tier: "verified",
          verification_summary: "verified",
          summary_confidence: 0.9,
        },
      ],
      active_resume: null,
      github_identity_status: "not_linked",
      profile_completeness: {
        has_active_resume: false,
        has_project_evidence: true,
        has_verified_evidence: true,
        has_evidence_backed_skills: true,
        has_github_identity: false,
      },
    });
    vi.spyOn(api, "applications").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "automationReviewQueue").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "jobDiscoveries").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "evidences").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
  }

  it("renders unified Overview merging Overview and Lumina Intel without duplicate summary cards", async () => {
    mockDashboardApis();
    const onNavigateTab = vi.fn();

    render(
      <ThemeProvider>
        <StudentDashboard token="token" activeTab="overview" onNavigateTab={onNavigateTab} />
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Every skill backed by proof.")).toBeInTheDocument();
    });

    expect(screen.getByText("VERIFIED SKILL INVENTORY (1)")).toBeInTheDocument();
    expect(await screen.findByText("Verified Candidate Dossier")).toBeInTheDocument();
    expect(screen.getByText("Evidence Lifecycle & Extraction")).toBeInTheDocument();
    // Summary metrics from Overview are shown once (not duplicated inside UnifiedCandidateProfile)
    expect(screen.getAllByText("TOTAL SKILLS")).toHaveLength(1);
    expect(screen.getAllByText("VERIFIED SKILLS")).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "Upload Evidence" }));
    expect(onNavigateTab).toHaveBeenCalledWith("profile_evidence");

    fireEvent.click(screen.getByRole("button", { name: "View Ranked Matches" }));
    expect(onNavigateTab).toHaveBeenCalledWith("placements_internships");
  });

  it("renders blank page containers without dummy content for newly introduced unimplemented routes", async () => {
    mockDashboardApis();

    const blankTabs = [
      "upskill_aptitude",
      "upskill_soft_skills",
      "events_club_connect",
      "profile_overview",
      "profile_badging",
    ] as const;

    for (const tab of blankTabs) {
      const { unmount } = render(
        <ThemeProvider>
          <AuthProvider>
            <StudentDashboard token="token" activeTab={tab} />
          </AuthProvider>
        </ThemeProvider>
      );

      await act(async () => {
        await Promise.resolve();
      });

      const container = screen.getByTestId(`blank-feature-${tab}`);
      expect(container).toBeEmptyDOMElement();
      unmount();
    }
  });

  it("renders LanguageSelector inside Profile Settings", async () => {
    mockDashboardApis();

    render(
      <ThemeProvider>
        <AuthProvider>
          <StudentDashboard token="token" activeTab="profile_settings" />
        </AuthProvider>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Settings" })).toBeInTheDocument();
    });

    expect(screen.getByLabelText("Select interface language")).toBeInTheDocument();
  });
});
