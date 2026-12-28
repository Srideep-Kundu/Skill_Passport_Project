import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../../auth/AuthContext";
import { LocalizationProvider } from "../../localization/LocalizationProvider";
import { ThemeProvider } from "../../theme/ThemeContext";
import { api } from "../../api";
import { RecruiterHeader } from "./RecruiterHeader";
import { RecruiterProfileModal } from "./RecruiterProfileModal";
import { SecondaryNavigationBar } from "./SecondaryNavigationBar";
import {
  getRecruiterPrimaryCategoryConfig,
  getRecruiterRouteMeta,
  type RecruiterProfileRouteId,
  type RecruiterRouteId,
} from "../../navigation/recruiterNavigation";

function renderRecruiterHeader(
  activeRoute: RecruiterRouteId = "overview",
  isDarkMode = false,
  onNavigate = vi.fn(),
  onOpenProfileModal = vi.fn(),
  fullName: string | null = "Jordan Blake",
  companyName: string | null = "Acme Labs",
  profilePictureUrl: string | null = null
) {
  return {
    onNavigate,
    onOpenProfileModal,
    ...render(
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <RecruiterHeader
              email="jordan.blake@acmelabs.io"
              fullName={fullName}
              companyName={companyName}
              profilePictureUrl={profilePictureUrl}
              role="recruiter"
              activeRoute={activeRoute}
              onNavigate={onNavigate}
              onOpenProfileModal={onOpenProfileModal}
              onSignOut={vi.fn()}
              signOutLabel="Sign Out"
              isDarkMode={isDarkMode}
            />
          </LocalizationProvider>
        </AuthProvider>
      </ThemeProvider>
    ),
  };
}

describe("RecruiterHeader and RecruiterProfileModal", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders 4 primary items and exact right header controls without search bar", () => {
    renderRecruiterHeader("overview");

    expect(screen.queryByText(/Search/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Select interface language")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Workspace notifications" })).not.toBeInTheDocument();

    const primaryNav = screen.getByRole("navigation", { name: "Primary recruiter navigation" });
    const buttons = within(primaryNav).getAllByRole("button");
    expect(buttons.map((b) => b.textContent?.trim())).toEqual([
      "Overview",
      "Talent Programs",
      "Insights",
      "Hiring Hub",
    ]);

    const greeting = screen.getByText("Hi, Jordan Blake");
    const themeToggle = screen.getByRole("button", { name: /Switch to (light|dark) mode/i });
    const avatarBtn = screen.getByRole("button", { name: "Recruiter profile menu" });

    expect(avatarBtn).toHaveTextContent("JB");
    expect(avatarBtn).not.toHaveTextContent("Jordan Blake");

    expect(
      greeting.compareDocumentPosition(themeToggle) & Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy();
    expect(
      themeToggle.compareDocumentPosition(avatarBtn) & Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy();
  });

  it("renders secondary tabs for Insights in exact order outside header and auto-selects first tab", () => {
    const onNavigate = vi.fn();
    const meta = getRecruiterRouteMeta("insights_evidence_graph");
    const category = getRecruiterPrimaryCategoryConfig(meta.primaryCategoryId);

    render(
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <RecruiterHeader
              email="jordan@acme.io"
              fullName="Jordan Blake"
              role="recruiter"
              activeRoute="insights_evidence_graph"
              onNavigate={onNavigate}
              onOpenProfileModal={vi.fn()}
              onSignOut={vi.fn()}
              signOutLabel="Sign Out"
              isDarkMode={false}
            />
            <SecondaryNavigationBar
              tabs={category?.secondaryTabs ?? []}
              activeTabId={meta.secondaryTabId}
              onSelect={(id) => onNavigate(id as RecruiterRouteId)}
              isDarkMode={false}
              ariaLabel="Insights secondary navigation"
            />
          </LocalizationProvider>
        </AuthProvider>
      </ThemeProvider>
    );

    const header = screen.getByRole("banner");
    const secondaryNav = screen.getByRole("navigation", { name: "Insights secondary navigation" });
    expect(header.contains(secondaryNav)).toBe(false);

    const tabs = within(secondaryNav).getAllByRole("button");
    expect(tabs.map((t) => t.textContent?.trim())).toEqual([
      "Evidence Graph",
      "Talent Discovery",
      "Candidate Comparison",
      "Explainable Matching",
      "Skill Intelligence",
    ]);

    const primaryNav = screen.getByRole("navigation", { name: "Primary recruiter navigation" });
    fireEvent.click(within(primaryNav).getByRole("button", { name: "Talent Programs" }));
    expect(onNavigate).toHaveBeenCalledWith("talent_project_assessment");

    fireEvent.click(within(primaryNav).getByRole("button", { name: "Hiring Hub" }));
    expect(onNavigate).toHaveBeenCalledWith("hiring_candidate_applications");
  });

  it("opens recruiter profile modal with Profile, Organization, and Settings (no student Evidence or Badging)", async () => {
    vi.spyOn(api, "getMe").mockResolvedValue({
      id: "r-1",
      email: "jordan@acme.io",
      role: "recruiter",
      preferred_locale: "en",
      full_name: "Jordan Blake",
      company_name: "Acme Labs",
      profile_picture_url: null,
    });
    vi.spyOn(api, "getRecruiterAnalytics").mockResolvedValue({
      company_name: "Acme Labs",
      active_postings: 3,
      total_applicants: 18,
      shortlisted_candidates: 6,
      interviews_scheduled: 3,
      offers_extended: 2,
      offers_accepted: 1,
      top_demanded_skills: [],
      most_common_applicant_gaps: [],
      recruitment_funnel: [],
    });

    const onSelectSection = vi.fn<(s: RecruiterProfileRouteId) => void>();
    render(
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <RecruiterProfileModal
              open
              section="recruiter_organization"
              token="tok"
              email="jordan@acme.io"
              role="recruiter"
              userProfile={{
                id: "r-1",
                email: "jordan@acme.io",
                role: "recruiter",
                preferred_locale: "en",
                full_name: "Jordan Blake",
                company_name: "Acme Labs",
                profile_picture_url: null,
              }}
              onUserProfileUpdated={vi.fn()}
              onSelectSection={onSelectSection}
              onClose={vi.fn()}
              onSignOut={vi.fn()}
              signOutLabel="Sign Out"
            />
          </LocalizationProvider>
        </AuthProvider>
      </ThemeProvider>
    );

    const dialog = screen.getByRole("dialog", { name: "Recruiter profile workspace" });
    const nav = within(dialog).getByRole("navigation", { name: "Recruiter profile sections" });
    expect(within(nav).getAllByRole("button").map((b) => b.textContent?.trim())).toEqual([
      "Profile",
      "Organization",
      "Settings",
    ]);
    expect(within(nav).queryByRole("button", { name: "Evidence" })).not.toBeInTheDocument();
    expect(within(nav).queryByRole("button", { name: "Badging" })).not.toBeInTheDocument();

    await waitFor(() => {
      expect(within(dialog).getByText("Hiring Footprint Summary")).toBeInTheDocument();
    });
    expect(within(dialog).getByText("18")).toBeInTheDocument();
  });
});
