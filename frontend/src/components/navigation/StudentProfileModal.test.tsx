import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, type AuthenticatedUser } from "../../api";
import { AuthProvider } from "../../auth/AuthContext";
import { LocalizationProvider } from "../../localization/LocalizationProvider";
import { ThemeProvider } from "../../theme/ThemeContext";
import type { StudentProfileRouteId } from "../../navigation/studentNavigation";
import { StudentProfileModal } from "./StudentProfileModal";

const baseUser: AuthenticatedUser = {
  id: "stu-1",
  email: "maya.rivera@university.edu",
  role: "student",
  preferred_locale: "en",
  full_name: "Maya Rivera",
  university: "Polytechnic Institute",
  graduation_year: 2027,
  github_username: "mayarivera",
  recruiter_evidence_consent: false,
  profile_picture_url: null,
};

function renderModal(
  initialSection: StudentProfileRouteId = "profile_overview",
  onClose = vi.fn(),
  onUserProfileUpdated = vi.fn()
) {
  function Wrapper() {
    return (
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <StudentProfileModal
              open
              section={initialSection}
              token="test-token"
              email={baseUser.email}
              role={baseUser.role}
              userProfile={baseUser}
              onUserProfileUpdated={onUserProfileUpdated}
              onSelectSection={vi.fn()}
              onClose={onClose}
              onSignOut={vi.fn()}
              signOutLabel="Sign Out"
            />
          </LocalizationProvider>
        </AuthProvider>
      </ThemeProvider>
    );
  }
  return { onClose, onUserProfileUpdated, ...render(<Wrapper />) };
}

describe("StudentProfileModal", () => {
  beforeEach(() => {
    vi.spyOn(api, "getMe").mockResolvedValue(baseUser);
    vi.spyOn(api, "passport").mockResolvedValue({
      skills: [
        {
          id: "ss-1",
          skill_id: "py",
          canonical_name: "Python",
          extraction_confidence: 0.92,
          verification_tier: "verified",
          source_evidence_id: "ev-1",
          evidence_span: "Built API",
        },
      ],
      evidence: [],
    });
    vi.spyOn(api, "candidateProfile").mockResolvedValue({
      student_id: "stu-1",
      skills: [],
      active_resume: null,
      github_identity_status: "claimed",
      profile_completeness: {
        has_active_resume: false,
        has_project_evidence: true,
        has_verified_evidence: true,
        has_evidence_backed_skills: true,
        has_github_identity: true,
      },
    });
    vi.spyOn(api, "recruiterEvidenceConsent").mockResolvedValue({ recruiter_evidence_consent: false });
    vi.spyOn(api, "getStudentAchievements").mockResolvedValue([
      {
        id: "ach-1",
        student_id: "stu-1",
        title: "National Hackathon Winner",
        achievement_type: "hackathon",
        issuer_organization: "IEEE",
        issue_date: "2026-03-01T00:00:00Z",
        description: "First place in cloud track.",
        proof_url: "https://example.test/cert",
        verification_status: "verified",
        evidence_id: null,
        created_at: "2026-03-02T00:00:00Z",
      },
    ]);
    vi.spyOn(api, "automationPolicies").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "automationReviewQueue").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "resumes").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "linkedinImports").mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 });
    vi.spyOn(api, "getDigiLockerStatus").mockResolvedValue({
      is_linked: false,
      linked_at: null,
      last_sync_at: null,
      masked_aadhaar: null,
      available_documents_count: 0,
      imported_credentials_count: 0,
    });
    vi.spyOn(api, "getDigiLockerDocuments").mockResolvedValue([]);
    vi.spyOn(api, "githubIdentity").mockResolvedValue({
      github_username: "mayarivera",
      association_status: "claimed",
      identity_authenticated: false,
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders translucent two-column modal with user identity, vertical navigation, and profile editing", async () => {
    const onUserProfileUpdated = vi.fn();
    vi.spyOn(api, "updateMe").mockResolvedValue({ ...baseUser, full_name: "Maya R. Rivera" });

    renderModal("profile_overview", vi.fn(), onUserProfileUpdated);

    const dialog = screen.getByRole("dialog", { name: "Student profile workspace" });
    expect(dialog).toHaveClass("lumina-glass-modal");
    expect(within(dialog).getByText("Maya Rivera")).toBeInTheDocument();
    expect(within(dialog).getByText("maya.rivera@university.edu")).toBeInTheDocument();

    const nav = within(dialog).getByRole("navigation", { name: "Profile modal sections" });
    expect(within(nav).getAllByRole("button").map((b) => b.textContent?.trim())).toEqual([
      "Profile",
      "Evidence",
      "Badging",
      "Settings",
    ]);

    const nameInput = within(dialog).getByLabelText("Full Name");
    fireEvent.change(nameInput, { target: { value: "Maya R. Rivera" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save Profile" }));

    await waitFor(() => {
      expect(api.updateMe).toHaveBeenCalledWith(
        {
          full_name: "Maya R. Rivera",
          university: "Polytechnic Institute",
          graduation_year: 2027,
        },
        "test-token"
      );
    });
    expect(onUserProfileUpdated).toHaveBeenCalledWith(
      expect.objectContaining({ full_name: "Maya R. Rivera" })
    );
  });

  it("uploads profile picture via camera action and closes on close button or Escape", async () => {
    const onClose = vi.fn();
    const onUserProfileUpdated = vi.fn();
    vi.spyOn(api, "uploadAvatar").mockResolvedValue({
      ...baseUser,
      profile_picture_url: "/uploads/avatars/maya.png",
    });

    renderModal("profile_overview", onClose, onUserProfileUpdated);

    const fileInput = screen.getByLabelText("Upload profile picture");
    const file = new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "avatar.png", { type: "image/png" });
    fireEvent.change(fileInput, { target: { files: [file] } });

    await waitFor(() => {
      expect(api.uploadAvatar).toHaveBeenCalledWith(file, "test-token");
    });
    expect(onUserProfileUpdated).toHaveBeenCalledWith(
      expect.objectContaining({ profile_picture_url: "/uploads/avatars/maya.png" })
    );

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Close profile modal" }));
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it("renders Badging and Settings sections with existing badges, achievements, and language selector", async () => {
    const { rerender } = render(
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <StudentProfileModal
              open
              section="profile_badging"
              token="test-token"
              email={baseUser.email}
              role={baseUser.role}
              userProfile={baseUser}
              onUserProfileUpdated={vi.fn()}
              onSelectSection={vi.fn()}
              onClose={vi.fn()}
              onSignOut={vi.fn()}
              signOutLabel="Sign Out"
            />
          </LocalizationProvider>
        </AuthProvider>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Python")).toBeInTheDocument();
      expect(screen.getByText("National Hackathon Winner")).toBeInTheDocument();
    });

    rerender(
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <StudentProfileModal
              open
              section="profile_settings"
              token="test-token"
              email={baseUser.email}
              role={baseUser.role}
              userProfile={baseUser}
              onUserProfileUpdated={vi.fn()}
              onSelectSection={vi.fn()}
              onClose={vi.fn()}
              onSignOut={vi.fn()}
              signOutLabel="Sign Out"
            />
          </LocalizationProvider>
        </AuthProvider>
      </ThemeProvider>
    );

    expect(screen.getByLabelText("Select interface language")).toBeInTheDocument();
    expect(screen.getByText("Recruiter Raw Evidence Consent")).toBeInTheDocument();
  });

  it("renders Evidence secondary tabs (Resume, LinkedIn, DigiLocker, GitHub) with Resume selected by default", async () => {
    renderModal("profile_evidence");

    const dialog = screen.getByRole("dialog", { name: "Student profile workspace" });
    const leftNav = within(dialog).getByRole("navigation", { name: "Profile modal sections" });
    expect(within(leftNav).getAllByRole("button").map((b) => b.textContent?.trim())).toEqual([
      "Profile",
      "Evidence",
      "Badging",
      "Settings",
    ]);

    const evidenceNav = within(dialog).getByRole("navigation", { name: "Evidence secondary navigation" });
    const evidenceTabs = within(evidenceNav).getAllByRole("button");
    expect(evidenceTabs.map((t) => t.textContent?.trim())).toEqual([
      "Resume",
      "LinkedIn",
      "DigiLocker",
      "GitHub",
    ]);
    expect(within(evidenceNav).getByRole("button", { name: "Resume" })).toHaveAttribute("aria-current", "page");

    expect(await within(dialog).findByText("Resume Intelligence")).toBeInTheDocument();

    fireEvent.click(within(evidenceNav).getByRole("button", { name: "LinkedIn" }));
    expect(within(evidenceNav).getByRole("button", { name: "LinkedIn" })).toHaveAttribute("aria-current", "page");
    expect(await within(dialog).findByText("LinkedIn Intelligence")).toBeInTheDocument();
    expect(within(dialog).queryByText("Resume Intelligence")).not.toBeInTheDocument();

    fireEvent.click(within(evidenceNav).getByRole("button", { name: "DigiLocker" }));
    expect(within(evidenceNav).getByRole("button", { name: "DigiLocker" })).toHaveAttribute("aria-current", "page");
    expect(
      await within(dialog).findByText("DigiLocker & Real-Time Aadhaar Verification Gateway")
    ).toBeInTheDocument();
    expect(within(dialog).queryByText("LinkedIn Intelligence")).not.toBeInTheDocument();

    fireEvent.click(within(evidenceNav).getByRole("button", { name: "GitHub" }));
    expect(within(evidenceNav).getByRole("button", { name: "GitHub" })).toHaveAttribute("aria-current", "page");
    expect(await within(dialog).findByText("GitHub Project Verification")).toBeInTheDocument();
  });
});
