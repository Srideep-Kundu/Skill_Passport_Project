import { describe, expect, it } from "vitest";
import {
  getRecruiterInitials,
  getRecruiterPrimaryCategoryConfig,
  getRecruiterRouteMeta,
  RECRUITER_PRIMARY_CATEGORIES,
  RECRUITER_PROFILE_MENU_ITEMS,
  resolveRecruiterRoute,
  resolveRecruiterRouteFromPath,
} from "./recruiterNavigation";

describe("recruiterNavigation config", () => {
  it("defines primary categories in the exact required order", () => {
    expect(RECRUITER_PRIMARY_CATEGORIES.map((c) => c.label)).toEqual([
      "Overview",
      "Talent Programs",
      "Insights",
      "Hiring Hub",
    ]);
  });

  it("defines the exact secondary tabs for each recruiter category", () => {
    const byId = Object.fromEntries(
      RECRUITER_PRIMARY_CATEGORIES.map((c) => [c.id, c])
    );

    expect(byId.overview.secondaryTabs).toEqual([]);
    expect(byId.talent_programs.secondaryTabs.map((t) => t.label)).toEqual([
      "Project Assessment",
      "Internship Management",
    ]);
    expect(byId.insights.secondaryTabs.map((t) => t.label)).toEqual([
      "Evidence Graph",
      "Talent Discovery",
      "Candidate Comparison",
      "Explainable Matching",
      "Skill Intelligence",
    ]);
    expect(byId.hiring_hub.secondaryTabs.map((t) => t.label)).toEqual([
      "Candidate Applications",
      "Analytics",
    ]);
  });

  it("defines recruiter-specific profile menu options without student sections", () => {
    const labels = RECRUITER_PROFILE_MENU_ITEMS.map((item) => item.label);
    expect(labels).toEqual(["Profile", "Organization", "Settings"]);
    expect(labels).not.toContain("Evidence");
    expect(labels).not.toContain("Badging");
  });

  it("redirects category roots and legacy paths to canonical recruiter routes", () => {
    expect(resolveRecruiterRouteFromPath("/")).toEqual({
      routeId: "overview",
      canonicalPath: "/overview",
      wasRedirected: true,
    });
    expect(resolveRecruiterRouteFromPath("/talent-programs")).toEqual({
      routeId: "talent_project_assessment",
      canonicalPath: "/talent-programs/project-assessment",
      wasRedirected: true,
    });
    expect(resolveRecruiterRouteFromPath("/insights")).toEqual({
      routeId: "insights_evidence_graph",
      canonicalPath: "/insights/evidence-graph",
      wasRedirected: true,
    });
    expect(resolveRecruiterRouteFromPath("/hiring-hub")).toEqual({
      routeId: "hiring_candidate_applications",
      canonicalPath: "/hiring-hub/candidate-applications",
      wasRedirected: true,
    });
    expect(resolveRecruiterRouteFromPath("/matches")).toEqual({
      routeId: "insights_explainable_matching",
      canonicalPath: "/insights/explainable-matching",
      wasRedirected: true,
    });
    expect(resolveRecruiterRouteFromPath("/project-assessments")).toEqual({
      routeId: "talent_project_assessment",
      canonicalPath: "/talent-programs/project-assessment",
      wasRedirected: true,
    });
    expect(resolveRecruiterRouteFromPath("/analytics")).toEqual({
      routeId: "hiring_analytics",
      canonicalPath: "/hiring-hub/analytics",
      wasRedirected: true,
    });
  });

  it("maps legacy tab identifiers cleanly", () => {
    expect(resolveRecruiterRoute("overview")).toBe("overview");
    expect(resolveRecruiterRoute("project_assessments")).toBe("talent_project_assessment");
    expect(resolveRecruiterRoute("internships")).toBe("talent_internship_management");
    expect(resolveRecruiterRoute("evidence_graph")).toBe("insights_evidence_graph");
    expect(resolveRecruiterRoute("discovery")).toBe("insights_talent_discovery");
    expect(resolveRecruiterRoute("comparison")).toBe("insights_candidate_comparison");
    expect(resolveRecruiterRoute("matches")).toBe("insights_explainable_matching");
    expect(resolveRecruiterRoute("skills")).toBe("insights_skill_intelligence");
    expect(resolveRecruiterRoute("applications")).toBe("hiring_candidate_applications");
    expect(resolveRecruiterRoute("analytics")).toBe("hiring_analytics");
    expect(getRecruiterPrimaryCategoryConfig("insights")?.defaultRouteId).toBe("insights_evidence_graph");
    expect(getRecruiterRouteMeta("insights_talent_discovery").path).toBe("/insights/talent-discovery");
    expect(getRecruiterInitials("Jordan Blake")).toBe("JB");
  });
});
