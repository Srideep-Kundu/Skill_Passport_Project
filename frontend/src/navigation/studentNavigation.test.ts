import { describe, expect, it } from "vitest";
import {
  getStudentInitials,
  getStudentRouteMeta,
  resolveStudentRoute,
  resolveStudentRouteFromPath,
  STUDENT_PRIMARY_CATEGORIES,
  STUDENT_PROFILE_MENU_ITEMS,
} from "./studentNavigation";

describe("studentNavigation config", () => {
  it("defines primary categories in the exact required order", () => {
    expect(STUDENT_PRIMARY_CATEGORIES.map((c) => c.label)).toEqual([
      "Overview",
      "Upskill",
      "Placements",
      "Events",
      "Social",
    ]);
  });

  it("defines the exact secondary tabs for each category", () => {
    const byId = Object.fromEntries(STUDENT_PRIMARY_CATEGORIES.map((c) => [c.id, c]));

    expect(byId.overview.secondaryTabs).toEqual([]);
    expect(byId.upskill.secondaryTabs.map((t) => t.label)).toEqual([
      "Skill Gaps & Goals",
      "Skill Assessment",
      "Learning Hub",
      "Aptitude",
      "Soft Skills",
    ]);
    expect(byId.placements.secondaryTabs.map((t) => t.label)).toEqual([
      "Campus Placements",
      "Job Opportunities",
      "Internships",
    ]);
    expect(byId.events.secondaryTabs.map((t) => t.label)).toEqual([
      "Mentorship",
      "Hackathons",
      "Team Formation",
      "Club Connect",
    ]);
    expect(byId.social.secondaryTabs.map((t) => t.label)).toEqual([
      "Feed",
      "My Network",
      "Messages",
    ]);
  });

  it("defines the exact profile dropdown options", () => {
    expect(STUDENT_PROFILE_MENU_ITEMS.map((item) => item.label)).toEqual([
      "Profile",
      "Evidence",
      "Badging",
      "Settings",
    ]);
  });

  it("redirects category roots and legacy paths to canonical student routes", () => {
    expect(resolveStudentRouteFromPath("/")).toEqual({
      routeId: "overview",
      canonicalPath: "/overview",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/upskill")).toEqual({
      routeId: "upskill_gaps",
      canonicalPath: "/upskill/skill-gaps-goals",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/placements")).toEqual({
      routeId: "placements_campus",
      canonicalPath: "/placements/campus-placements",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/events")).toEqual({
      routeId: "events_mentorship",
      canonicalPath: "/events/mentorship",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/social")).toEqual({
      routeId: "social_feed",
      canonicalPath: "/social/feed",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/social/feed")).toEqual({
      routeId: "social_feed",
      canonicalPath: "/social/feed",
      wasRedirected: false,
    });
    expect(resolveStudentRouteFromPath("/social/club-connect")).toEqual({
      routeId: "events_club_connect",
      canonicalPath: "/events/club-connect",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/social/soft-skills")).toEqual({
      routeId: "upskill_soft_skills",
      canonicalPath: "/upskill/soft-skills",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/passport")).toEqual({
      routeId: "overview",
      canonicalPath: "/overview",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/evidence")).toEqual({
      routeId: "profile_evidence",
      canonicalPath: "/profile/evidence",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/github")).toEqual({
      routeId: "profile_evidence",
      canonicalPath: "/profile/evidence",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/matches")).toEqual({
      routeId: "placements_internships",
      canonicalPath: "/placements/internships",
      wasRedirected: true,
    });
    expect(resolveStudentRouteFromPath("/unknown-route")).toEqual({
      routeId: "overview",
      canonicalPath: "/overview",
      wasRedirected: true,
    });
  });

  it("resolves direct canonical paths without redirect", () => {
    expect(resolveStudentRouteFromPath("/upskill/aptitude")).toEqual({
      routeId: "upskill_aptitude",
      canonicalPath: "/upskill/aptitude",
      wasRedirected: false,
    });
    expect(resolveStudentRouteFromPath("/profile/evidence")).toEqual({
      routeId: "profile_evidence",
      canonicalPath: "/profile/evidence",
      wasRedirected: false,
    });
  });

  it("maps legacy tab identifiers to canonical routes", () => {
    expect(resolveStudentRoute("passport")).toBe("overview");
    expect(resolveStudentRoute("gaps")).toBe("upskill_gaps");
    expect(resolveStudentRoute("assessments")).toBe("upskill_assessment");
    expect(resolveStudentRoute("project_assessments")).toBe("upskill_assessment");
    expect(resolveStudentRoute("learning")).toBe("upskill_learning");
    expect(resolveStudentRoute("placements")).toBe("placements_campus");
    expect(resolveStudentRoute("discovery")).toBe("placements_jobs");
    expect(resolveStudentRoute("matches")).toBe("placements_internships");
    expect(resolveStudentRoute("collaborations")).toBe("events_mentorship");
    expect(resolveStudentRoute("teams")).toBe("events_team_formation");
    expect(resolveStudentRoute("evidence")).toBe("profile_evidence");
    expect(resolveStudentRoute("github")).toBe("profile_evidence");
    expect(resolveStudentRoute("social")).toBe("social_feed");
    expect(resolveStudentRoute("my-network")).toBe("social_network");
    expect(resolveStudentRoute("messages")).toBe("social_messages");
    expect(resolveStudentRouteFromPath("/social")).toEqual({
      routeId: "social_feed",
      canonicalPath: "/social/feed",
      wasRedirected: true,
    });
  });

  it("marks only newly introduced unimplemented routes as blank feature containers", () => {
    expect(getStudentRouteMeta("overview").isBlankFeature).toBe(false);
    expect(getStudentRouteMeta("profile_evidence").isBlankFeature).toBe(false);
    expect(getStudentRouteMeta("profile_settings").isBlankFeature).toBe(false);
    expect(getStudentRouteMeta("social_feed").isBlankFeature).toBe(false);
    expect(getStudentRouteMeta("social_network").isBlankFeature).toBe(false);
    expect(getStudentRouteMeta("social_messages").isBlankFeature).toBe(false);
    expect(getStudentRouteMeta("upskill_aptitude").isBlankFeature).toBeFalsy();
    expect(getStudentRouteMeta("upskill_soft_skills").isBlankFeature).toBe(true);
    expect(getStudentRouteMeta("events_club_connect").isBlankFeature).toBe(true);
    expect(getStudentRouteMeta("profile_overview").isBlankFeature).toBe(true);
    expect(getStudentRouteMeta("profile_badging").isBlankFeature).toBe(true);
  });

  it("computes initials from student email", () => {
    expect(getStudentInitials("maya.rivera@university.edu")).toBe("MR");
    expect(getStudentInitials("alex_patel@example.com")).toBe("AP");
    expect(getStudentInitials("student@example.com")).toBe("ST");
  });
});
