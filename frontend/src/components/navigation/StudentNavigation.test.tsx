import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../../auth/AuthContext";
import { LocalizationProvider } from "../../localization/LocalizationProvider";
import { ThemeProvider } from "../../theme/ThemeContext";
import { StudentHeader } from "./StudentHeader";
import { SecondaryNavigationBar } from "./SecondaryNavigationBar";
import {
  getPrimaryCategoryConfig,
  getStudentRouteMeta,
  type StudentProfileRouteId,
  type StudentRouteId,
} from "../../navigation/studentNavigation";

function renderHeader(
  activeRoute: StudentRouteId = "overview",
  isDarkMode = false,
  onNavigate = vi.fn(),
  onOpenProfileModal = vi.fn(),
  fullName: string | null = "Maya Rivera",
  profilePictureUrl: string | null = null
) {
  return {
    onNavigate,
    onOpenProfileModal,
    ...render(
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <StudentHeader
              email="maya.rivera@university.edu"
              fullName={fullName}
              profilePictureUrl={profilePictureUrl}
              role="student"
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

describe("StudentHeader navigation architecture", () => {
  it("renders primary navigation in exact order with user full name beside avatar and initials fallback", () => {
    renderHeader("overview");

    expect(screen.queryByText(/Search/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Select interface language")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Workspace notifications" })).not.toBeInTheDocument();

    const primaryNav = screen.getByRole("navigation", { name: "Primary student navigation" });
    const buttons = within(primaryNav).getAllByRole("button");
    expect(buttons.map((b) => b.textContent?.trim())).toEqual([
      "Overview",
      "Upskill",
      "Placements",
      "Events",
      "Social",
    ]);

    const greeting = screen.getByText("Hi, Maya Rivera");
    const themeToggle = screen.getByRole("button", { name: /Switch to (light|dark) mode/i });
    const profileTrigger = screen.getByRole("button", { name: "Student profile menu" });

    expect(profileTrigger).toHaveTextContent("MR");
    expect(profileTrigger).not.toHaveTextContent("Maya Rivera");

    // Verify exact horizontal order: Hi, Maya Rivera | Theme Toggle | Circular Profile Avatar
    expect(
      greeting.compareDocumentPosition(themeToggle) & Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy();
    expect(
      themeToggle.compareDocumentPosition(profileTrigger) & Node.DOCUMENT_POSITION_FOLLOWING
    ).toBeTruthy();
  });

  it("renders uploaded profile picture image in standalone circular avatar without name inside button", () => {
    renderHeader("overview", false, vi.fn(), vi.fn(), "Maya Rivera", "blob:private-avatar-fixture");

    expect(screen.getByText("Hi, Maya Rivera")).toBeInTheDocument();
    const profileTrigger = screen.getByRole("button", { name: "Student profile menu" });
    const avatarImg = within(profileTrigger).getByRole("img", { name: "Maya Rivera" });
    expect(avatarImg).toHaveAttribute("src", "blob:private-avatar-fixture");
    expect(profileTrigger).not.toHaveTextContent("Maya Rivera");
  });

  it("does not render a raw private upload path", () => {
    renderHeader(
      "overview",
      false,
      vi.fn(),
      vi.fn(),
      "Maya Rivera",
      "/uploads/avatars/maya.png",
    );

    const trigger = screen.getByRole("button", {
      name: "Student profile menu",
    });

    expect(within(trigger).queryByRole("img"))
      .not.toBeInTheDocument();

    expect(trigger).toHaveTextContent("MR");
  });

  it("renders SecondaryNavigationBar with only Upskill tabs and highlights active tab outside header", () => {
    const onNavigate = vi.fn();
    const routeMeta = getStudentRouteMeta("upskill_gaps");
    const category = getPrimaryCategoryConfig(routeMeta.primaryCategoryId);

    render(
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <StudentHeader
              email="maya.rivera@university.edu"
              fullName="Maya Rivera"
              role="student"
              activeRoute="upskill_gaps"
              onNavigate={onNavigate}
              onOpenProfileModal={vi.fn()}
              onSignOut={vi.fn()}
              signOutLabel="Sign Out"
              isDarkMode={false}
            />
            <SecondaryNavigationBar
              tabs={category?.secondaryTabs ?? []}
              activeTabId={routeMeta.secondaryTabId}
              onSelect={(id) => onNavigate(id as StudentRouteId)}
              isDarkMode={false}
              ariaLabel="Upskill secondary navigation"
            />
          </LocalizationProvider>
        </AuthProvider>
      </ThemeProvider>
    );

    const header = screen.getByRole("banner");
    const secondaryNav = screen.getByRole("navigation", { name: "Upskill secondary navigation" });
    expect(header.contains(secondaryNav)).toBe(false);

    const tabs = within(secondaryNav).getAllByRole("button");
    expect(tabs.map((t) => t.textContent?.trim())).toEqual([
      "Skill Gaps & Goals",
      "Skill Assessment",
      "Learning Hub",
      "Aptitude",
      "Soft Skills",
    ]);

    expect(within(secondaryNav).getByRole("button", { name: "Skill Gaps & Goals" })).toHaveAttribute(
      "aria-current",
      "page"
    );

    fireEvent.click(within(secondaryNav).getByRole("button", { name: "Aptitude" }));
    expect(onNavigate).toHaveBeenCalledWith("upskill_aptitude");
  });

  it("auto-selects the first secondary tab when clicking a primary category", () => {
    const onNavigate = vi.fn();
    renderHeader("overview", true, onNavigate);

    const primaryNav = screen.getByRole("navigation", { name: "Primary student navigation" });
    fireEvent.click(within(primaryNav).getByRole("button", { name: "Placements" }));
    expect(onNavigate).toHaveBeenCalledWith("placements_campus");

    fireEvent.click(within(primaryNav).getByRole("button", { name: "Events" }));
    expect(onNavigate).toHaveBeenCalledWith("events_mentorship");

    fireEvent.click(within(primaryNav).getByRole("button", { name: "Social" }));
    expect(onNavigate).toHaveBeenCalledWith("social_feed");

    const socialCategory = getPrimaryCategoryConfig("social");
    expect(socialCategory?.secondaryTabs.map((t) => t.label)).toEqual([
      "Feed",
      "My Network",
      "Messages",
    ]);
  });

  it("opens compact profile dropdown with Profile, Evidence, Badging, Settings and opens modal section instead of navigating page", () => {
    const onNavigate = vi.fn();
    const onOpenProfileModal = vi.fn<(section: StudentProfileRouteId) => void>();
    renderHeader("overview", false, onNavigate, onOpenProfileModal);

    const avatarBtn = screen.getByRole("button", { name: "Student profile menu" });
    fireEvent.click(avatarBtn);

    const menu = screen.getByRole("menu", { name: "Student profile options" });
    const items = within(menu).getAllByRole("menuitem");
    expect(items.map((item) => item.textContent?.trim())).toEqual([
      "Profile",
      "Evidence",
      "Badging",
      "Settings",
      "Sign Out",
    ]);

    fireEvent.click(within(menu).getByRole("menuitem", { name: "Evidence" }));
    expect(onOpenProfileModal).toHaveBeenCalledWith("profile_evidence");
    expect(onNavigate).not.toHaveBeenCalled();
    expect(screen.queryByRole("menu", { name: "Student profile options" })).not.toBeInTheDocument();

    fireEvent.click(avatarBtn);
    expect(screen.getByRole("menu", { name: "Student profile options" })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("menu", { name: "Student profile options" })).not.toBeInTheDocument();
  });
});
