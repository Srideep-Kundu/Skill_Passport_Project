import { getStudentInitials } from "./studentNavigation";

export type RecruiterPrimaryCategoryId =
  | "overview"
  | "talent_programs"
  | "insights"
  | "hiring_hub";

export type RecruiterSecondaryTabId =
  | "talent_project_assessment"
  | "talent_internship_management"
  | "insights_evidence_graph"
  | "insights_talent_discovery"
  | "insights_candidate_comparison"
  | "insights_explainable_matching"
  | "insights_skill_intelligence"
  | "hiring_candidate_applications"
  | "hiring_analytics";

export type RecruiterProfileRouteId =
  | "recruiter_profile"
  | "recruiter_organization"
  | "recruiter_settings";

export type RecruiterRouteId =
  | "overview"
  | RecruiterSecondaryTabId
  | RecruiterProfileRouteId;

export type LegacyRecruiterTab =
  | "project_assessments"
  | "evidence_graph"
  | "discovery"
  | "matches"
  | "candidates"
  | "comparison"
  | "skills"
  | "pipeline"
  | "internships"
  | "post_job"
  | "applications"
  | "analytics";

export type RecruiterTab = RecruiterRouteId | LegacyRecruiterTab;

export interface RecruiterSecondaryTabConfig {
  id: RecruiterSecondaryTabId;
  label: string;
  path: string;
  category: string;
  title: string;
  subtitle: string;
  isBlankFeature?: boolean;
}

export interface RecruiterPrimaryCategoryConfig {
  id: RecruiterPrimaryCategoryId;
  label: string;
  path: string;
  defaultRouteId: RecruiterRouteId;
  secondaryTabs: RecruiterSecondaryTabConfig[];
}

export interface RecruiterProfileItemConfig {
  id: RecruiterProfileRouteId;
  label: string;
  path: string;
  category: string;
  title: string;
  subtitle: string;
}

export const RECRUITER_PRIMARY_CATEGORIES: readonly RecruiterPrimaryCategoryConfig[] = [
  {
    id: "overview",
    label: "Overview",
    path: "/overview",
    defaultRouteId: "overview",
    secondaryTabs: [],
  },
  {
    id: "talent_programs",
    label: "Talent Programs",
    path: "/talent-programs",
    defaultRouteId: "talent_project_assessment",
    secondaryTabs: [
      {
        id: "talent_project_assessment",
        label: "Project Assessment",
        path: "/talent-programs/project-assessment",
        category: "TALENT PROGRAMS / PROJECT ASSESSMENT",
        title: "Automated GitHub Project Assessment & Ranking",
        subtitle:
          "Submit candidate GitHub repositories for automated code analysis, multi-dimensional scoring, and candidate shortlisting.",
      },
      {
        id: "talent_internship_management",
        label: "Internship Management",
        path: "/talent-programs/internship-management",
        category: "TALENT PROGRAMS / INTERNSHIP MANAGEMENT",
        title: "Internship & Opportunity Management",
        subtitle:
          "Define required skill taxonomies, manage active opportunity listings, and review ranked candidate pools.",
      },
    ],
  },
  {
    id: "insights",
    label: "Insights",
    path: "/insights",
    defaultRouteId: "insights_evidence_graph",
    secondaryTabs: [
      {
        id: "insights_evidence_graph",
        label: "Evidence Graph",
        path: "/insights/evidence-graph",
        category: "INSIGHTS / EVIDENCE GRAPH",
        title: "Candidate Evidence Graph & Provenance",
        subtitle:
          "Inspect multi-source verification trails linking code commits, assessments, and university credentials.",
      },
      {
        id: "insights_talent_discovery",
        label: "Talent Discovery",
        path: "/insights/talent-discovery",
        category: "INSIGHTS / TALENT DISCOVERY",
        title: "Talent Discovery & Verification Market",
        subtitle:
          "Filter pre-audited student candidates across partner universities with verified skill thresholds.",
      },
      {
        id: "insights_candidate_comparison",
        label: "Candidate Comparison",
        path: "/insights/candidate-comparison",
        category: "INSIGHTS / CANDIDATE COMPARISON",
        title: "Candidate Evidence Comparison",
        subtitle:
          "Side-by-side evaluation of candidates on evidence depth, project relevance, assessment scores, and gaps.",
      },
      {
        id: "insights_explainable_matching",
        label: "Explainable Matching",
        path: "/insights/explainable-matching",
        category: "INSIGHTS / EXPLAINABLE MATCHING",
        title: "Explainable Algorithmic Matches",
        subtitle:
          "Deconstruct match scores into deterministic overlap, semantic embeddings, and verifiable proof bonuses.",
      },
      {
        id: "insights_skill_intelligence",
        label: "Skill Intelligence",
        path: "/insights/skill-intelligence",
        category: "INSIGHTS / SKILL INTELLIGENCE",
        title: "Skill Gap & High-Potential Intelligence",
        subtitle:
          "Identify near-ready candidates, evaluate target role gaps, and sponsor structured guided upskilling pathways.",
      },
    ],
  },
  {
    id: "hiring_hub",
    label: "Hiring Hub",
    path: "/hiring-hub",
    defaultRouteId: "hiring_candidate_applications",
    secondaryTabs: [
      {
        id: "hiring_candidate_applications",
        label: "Candidate Applications",
        path: "/hiring-hub/candidate-applications",
        category: "HIRING HUB / CANDIDATE APPLICATIONS",
        title: "Candidate Applications & Staged Pipeline",
        subtitle:
          "Track candidate lifecycle from initial application through technical interviews to final offer.",
      },
      {
        id: "hiring_analytics",
        label: "Analytics",
        path: "/hiring-hub/analytics",
        category: "HIRING HUB / ANALYTICS",
        title: "Recruiter Analytics & Market Insights",
        subtitle:
          "Macro intelligence on skill demand velocity, supply-to-demand ratios, and recruitment conversion funnels.",
      },
    ],
  },
] as const;

export const RECRUITER_PROFILE_MENU_ITEMS: readonly RecruiterProfileItemConfig[] = [
  {
    id: "recruiter_profile",
    label: "Profile",
    path: "/profile",
    category: "RECRUITER / PROFILE",
    title: "Recruiter Profile",
    subtitle: "Manage your personal recruiter identity and avatar.",
  },
  {
    id: "recruiter_organization",
    label: "Organization",
    path: "/profile/organization",
    category: "RECRUITER / ORGANIZATION",
    title: "Organization & Hiring Scope",
    subtitle: "Manage your company details and live hiring footprint.",
  },
  {
    id: "recruiter_settings",
    label: "Settings",
    path: "/profile/settings",
    category: "RECRUITER / SETTINGS",
    title: "Account Settings",
    subtitle: "Manage your interface language and display theme preferences.",
  },
] as const;

export interface RecruiterRouteMeta {
  routeId: RecruiterRouteId;
  primaryCategoryId: RecruiterPrimaryCategoryId | null;
  secondaryTabId: RecruiterSecondaryTabId | null;
  profileItemId: RecruiterProfileRouteId | null;
  label: string;
  path: string;
  category: string;
  title: string;
  subtitle: string;
  isBlankFeature: boolean;
}

const RECRUITER_ROUTE_META_MAP: Record<RecruiterRouteId, RecruiterRouteMeta> = (() => {
  const map = {
    overview: {
      routeId: "overview",
      primaryCategoryId: "overview",
      secondaryTabId: null,
      profileItemId: null,
      label: "Overview",
      path: "/overview",
      category: "RECRUITER / OVERVIEW",
      title: "Evidence-Based Talent Intelligence Platform",
      subtitle:
        "Real-time candidate discovery, verified skill provenance, and deterministic matching without demographic bias.",
      isBlankFeature: false,
    },
  } as Record<RecruiterRouteId, RecruiterRouteMeta>;

  for (const cat of RECRUITER_PRIMARY_CATEGORIES) {
    for (const tab of cat.secondaryTabs) {
      map[tab.id] = {
        routeId: tab.id,
        primaryCategoryId: cat.id,
        secondaryTabId: tab.id,
        profileItemId: null,
        label: tab.label,
        path: tab.path,
        category: tab.category,
        title: tab.title,
        subtitle: tab.subtitle,
        isBlankFeature: Boolean(tab.isBlankFeature),
      };
    }
  }

  for (const item of RECRUITER_PROFILE_MENU_ITEMS) {
    map[item.id] = {
      routeId: item.id,
      primaryCategoryId: null,
      secondaryTabId: null,
      profileItemId: item.id,
      label: item.label,
      path: item.path,
      category: item.category,
      title: item.title,
      subtitle: item.subtitle,
      isBlankFeature: false,
    };
  }

  return map;
})();

const LEGACY_RECRUITER_TAB_TO_ROUTE: Record<string, RecruiterRouteId> = {
  overview: "overview",
  project_assessments: "talent_project_assessment",
  "project-assessment": "talent_project_assessment",
  "project-assessments": "talent_project_assessment",
  internships: "talent_internship_management",
  "internship-management": "talent_internship_management",
  post_job: "talent_internship_management",
  "post-job": "talent_internship_management",
  pipeline: "talent_internship_management",
  evidence_graph: "insights_evidence_graph",
  "evidence-graph": "insights_evidence_graph",
  discovery: "insights_talent_discovery",
  "talent-discovery": "insights_talent_discovery",
  comparison: "insights_candidate_comparison",
  "candidate-comparison": "insights_candidate_comparison",
  matches: "insights_explainable_matching",
  candidates: "insights_explainable_matching",
  "explainable-matching": "insights_explainable_matching",
  skills: "insights_skill_intelligence",
  "skill-intelligence": "insights_skill_intelligence",
  applications: "hiring_candidate_applications",
  "candidate-applications": "hiring_candidate_applications",
  analytics: "hiring_analytics",
  profile: "recruiter_profile",
  organization: "recruiter_organization",
  settings: "recruiter_settings",
};

const RECRUITER_PATH_TO_ROUTE: Record<
  string,
  { routeId: RecruiterRouteId; isRedirect: boolean }
> = (() => {
  const map: Record<string, { routeId: RecruiterRouteId; isRedirect: boolean }> = {};

  for (const meta of Object.values(RECRUITER_ROUTE_META_MAP)) {
    map[meta.path] = { routeId: meta.routeId, isRedirect: false };
  }

  // Root & category root redirects
  map["/"] = { routeId: "overview", isRedirect: true };
  map["/recruiter"] = { routeId: "overview", isRedirect: true };
  map["/recruiter/overview"] = { routeId: "overview", isRedirect: true };
  map["/talent-programs"] = {
    routeId: "talent_project_assessment",
    isRedirect: true,
  };
  map["/recruiter/talent-programs"] = {
    routeId: "talent_project_assessment",
    isRedirect: true,
  };
  map["/insights"] = {
    routeId: "insights_evidence_graph",
    isRedirect: true,
  };
  map["/recruiter/insights"] = {
    routeId: "insights_evidence_graph",
    isRedirect: true,
  };
  map["/hiring-hub"] = {
    routeId: "hiring_candidate_applications",
    isRedirect: true,
  };
  map["/recruiter/hiring-hub"] = {
    routeId: "hiring_candidate_applications",
    isRedirect: true,
  };

  // Legacy path redirects
  map["/project-assessments"] = { routeId: "talent_project_assessment", isRedirect: true };
  map["/project_assessments"] = { routeId: "talent_project_assessment", isRedirect: true };
  map["/internships"] = { routeId: "talent_internship_management", isRedirect: true };
  map["/post-job"] = { routeId: "talent_internship_management", isRedirect: true };
  map["/pipeline"] = { routeId: "talent_internship_management", isRedirect: true };
  map["/evidence-graph"] = { routeId: "insights_evidence_graph", isRedirect: true };
  map["/discovery"] = { routeId: "insights_talent_discovery", isRedirect: true };
  map["/comparison"] = { routeId: "insights_candidate_comparison", isRedirect: true };
  map["/matches"] = { routeId: "insights_explainable_matching", isRedirect: true };
  map["/candidates"] = { routeId: "insights_explainable_matching", isRedirect: true };
  map["/skills"] = { routeId: "insights_skill_intelligence", isRedirect: true };
  map["/applications"] = { routeId: "hiring_candidate_applications", isRedirect: true };
  map["/analytics"] = { routeId: "hiring_analytics", isRedirect: true };
  map["/organization"] = { routeId: "recruiter_organization", isRedirect: true };
  map["/settings"] = { routeId: "recruiter_settings", isRedirect: true };

  return map;
})();

function normalizePathname(pathname: string): string {
  const clean = pathname.split("?")[0]?.split("#")[0]?.trim().toLowerCase() || "/";
  if (clean.length > 1 && clean.endsWith("/")) {
    return clean.slice(0, -1);
  }
  return clean;
}

export function getRecruiterRouteMeta(routeId: RecruiterRouteId): RecruiterRouteMeta {
  return RECRUITER_ROUTE_META_MAP[routeId] ?? RECRUITER_ROUTE_META_MAP.overview;
}

export function getRecruiterPrimaryCategoryConfig(
  categoryId: RecruiterPrimaryCategoryId | null,
): RecruiterPrimaryCategoryConfig | null {
  if (!categoryId) return null;
  return RECRUITER_PRIMARY_CATEGORIES.find((cat) => cat.id === categoryId) ?? null;
}

export function resolveRecruiterRouteFromPath(pathname: string): {
  routeId: RecruiterRouteId;
  canonicalPath: string;
  wasRedirected: boolean;
} {
  const normalized = normalizePathname(pathname);
  const match = RECRUITER_PATH_TO_ROUTE[normalized];
  if (match) {
    return {
      routeId: match.routeId,
      canonicalPath: RECRUITER_ROUTE_META_MAP[match.routeId].path,
      wasRedirected: match.isRedirect,
    };
  }
  return {
    routeId: "overview",
    canonicalPath: RECRUITER_ROUTE_META_MAP.overview.path,
    wasRedirected: true,
  };
}

export function resolveRecruiterRoute(target: string): RecruiterRouteId {
  if (target in RECRUITER_ROUTE_META_MAP) {
    return target as RecruiterRouteId;
  }
  const normalized = target.trim().toLowerCase();
  if (normalized.startsWith("/")) {
    return resolveRecruiterRouteFromPath(normalized).routeId;
  }
  return LEGACY_RECRUITER_TAB_TO_ROUTE[normalized] ?? "overview";
}

export function isRecruiterProfileRoute(
  routeId: RecruiterRouteId,
): routeId is RecruiterProfileRouteId {
  return (
    routeId === "recruiter_profile" ||
    routeId === "recruiter_organization" ||
    routeId === "recruiter_settings"
  );
}

export function getRecruiterInitials(nameOrCompanyOrEmail: string): string {
  return getStudentInitials(nameOrCompanyOrEmail);
}
