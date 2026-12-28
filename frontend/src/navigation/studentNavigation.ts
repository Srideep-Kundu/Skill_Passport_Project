export type StudentPrimaryCategoryId =
  | "overview"
  | "upskill"
  | "placements"
  | "events"
  | "social";

export type StudentSecondaryTabId =
  | "upskill_gaps"
  | "upskill_assessment"
  | "upskill_learning"
  | "upskill_aptitude"
  | "upskill_soft_skills"
  | "placements_campus"
  | "placements_jobs"
  | "placements_internships"
  | "events_mentorship"
  | "events_hackathons"
  | "events_team_formation"
  | "events_club_connect"
  | "social_feed"
  | "social_network"
  | "social_messages";

export type StudentProfileRouteId =
  | "profile_overview"
  | "profile_evidence"
  | "profile_badging"
  | "profile_settings";

export type StudentRouteId =
  | "overview"
  | StudentSecondaryTabId
  | StudentProfileRouteId;

export type LegacyStudentTab =
  | "passport"
  | "evidence"
  | "gaps"
  | "assessments"
  | "project_assessments"
  | "learning"
  | "placements"
  | "collaborations"
  | "github"
  | "matches"
  | "discovery"
  | "teams";

export type StudentTab = StudentRouteId | LegacyStudentTab;

export interface StudentSecondaryTabConfig {
  id: StudentSecondaryTabId;
  label: string;
  path: string;
  category: string;
  title: string;
  subtitle: string;
  isBlankFeature?: boolean;
}

export interface StudentPrimaryCategoryConfig {
  id: StudentPrimaryCategoryId;
  label: string;
  path: string;
  defaultRouteId: StudentRouteId;
  secondaryTabs: StudentSecondaryTabConfig[];
}

export interface StudentProfileItemConfig {
  id: StudentProfileRouteId;
  label: string;
  path: string;
  category: string;
  title: string;
  subtitle: string;
  isBlankFeature?: boolean;
}

export const STUDENT_PRIMARY_CATEGORIES: readonly StudentPrimaryCategoryConfig[] = [
  {
    id: "overview",
    label: "Overview",
    path: "/overview",
    defaultRouteId: "overview",
    secondaryTabs: [],
  },
  {
    id: "upskill",
    label: "Upskill",
    path: "/upskill",
    defaultRouteId: "upskill_gaps",
    secondaryTabs: [
      {
        id: "upskill_gaps",
        label: "Skill Gaps & Goals",
        path: "/upskill/skill-gaps-goals",
        category: "UPSKILL / SKILL GAPS & GOALS",
        title: "Career Goals & Skill Gap Analysis",
        subtitle: "Compare your verified passport against target roles to identify critical missing competencies.",
      },
      {
        id: "upskill_assessment",
        label: "Skill Assessment",
        path: "/upskill/skill-assessment",
        category: "UPSKILL / SKILL ASSESSMENT",
        title: "Skill & Project Assessments",
        subtitle: "Complete recruiter-assigned GitHub repository evaluations and standardized diagnostic tests.",
      },
      {
        id: "upskill_learning",
        label: "Learning Hub",
        path: "/upskill/learning-hub",
        category: "UPSKILL / LEARNING HUB",
        title: "Adaptive Learning Hub",
        subtitle: "Curated coursework and resources directly addressing your career readiness gaps.",
      },
      {
        id: "upskill_aptitude",
        label: "Aptitude",
        path: "/upskill/aptitude",
        category: "UPSKILL / APTITUDE",
        title: "Intelligent Aptitude Platform",
        subtitle: "Practice, adaptive difficulty, mock tests, real-time Arena, analytics, and smart spaced-repetition revision.",
      },
      {
        id: "upskill_soft_skills",
        label: "Soft Skills",
        path: "/upskill/soft-skills",
        category: "UPSKILL / SOFT SKILLS",
        title: "Soft Skills",
        subtitle: "",
        isBlankFeature: true,
      },
    ],
  },
  {
    id: "placements",
    label: "Placements",
    path: "/placements",
    defaultRouteId: "placements_campus",
    secondaryTabs: [
      {
        id: "placements_campus",
        label: "Campus Placements",
        path: "/placements/campus-placements",
        category: "PLACEMENTS / CAMPUS PLACEMENTS",
        title: "Campus Placement Drives",
        subtitle: "Apply directly to verified institutional placement opportunities with full evidence portfolios.",
      },
      {
        id: "placements_jobs",
        label: "Job Opportunities",
        path: "/placements/job-opportunities",
        category: "PLACEMENTS / JOB OPPORTUNITIES",
        title: "Job Opportunities",
        subtitle: "Intelligent job search automation, background polling, and recruiter evidence controls.",
      },
      {
        id: "placements_internships",
        label: "Internships",
        path: "/placements/internships",
        category: "PLACEMENTS / INTERNSHIPS",
        title: "Ranked Internship Opportunities",
        subtitle: "Audit match scores, exact taxonomical overlaps, and semantic embedding proximity.",
      },
    ],
  },
  {
    id: "events",
    label: "Events",
    path: "/events",
    defaultRouteId: "events_mentorship",
    secondaryTabs: [
      {
        id: "events_mentorship",
        label: "Mentorship",
        path: "/events/mentorship",
        category: "EVENTS / MENTORSHIP",
        title: "Industry Mentorship",
        subtitle: "Book 1-on-1 industry mentorship slots with verified engineering and product leaders.",
      },
      {
        id: "events_hackathons",
        label: "Hackathons",
        path: "/events/hackathons",
        category: "EVENTS / HACKATHONS",
        title: "Hackathons & Innovation Challenges",
        subtitle: "Enter industry-hosted innovation challenges and collaborative engineering tracks.",
      },
      {
        id: "events_team_formation",
        label: "Team Formation",
        path: "/events/team-formation",
        category: "EVENTS / TEAM FORMATION",
        title: "Deterministic Team Formation",
        subtitle: "Assemble balanced engineering teams based on verifiable complementary skill coverage.",
      },
      {
        id: "events_club_connect",
        label: "Club Connect",
        path: "/events/club-connect",
        category: "EVENTS / CLUB CONNECT",
        title: "Club Connect",
        subtitle: "",
        isBlankFeature: true,
      },
    ],
  },
  {
    id: "social",
    label: "Social",
    path: "/social",
    defaultRouteId: "social_feed",
    secondaryTabs: [
      {
        id: "social_feed",
        label: "Feed",
        path: "/social/feed",
        category: "SOCIAL / FEED",
        title: "Social Feed",
        subtitle: "Verified skill updates, project showcases, collaborations, and peer feedback.",
      },
      {
        id: "social_network",
        label: "My Network",
        path: "/social/my-network",
        category: "SOCIAL / MY NETWORK",
        title: "My Network",
        subtitle: "Intelligent peer discovery, mutual connections, and verified student circles.",
      },
      {
        id: "social_messages",
        label: "Messages",
        path: "/social/messages",
        category: "SOCIAL / MESSAGES",
        title: "Messages",
        subtitle: "Real-time 1-on-1 conversations, collaboration threads, and message requests.",
      },
    ],
  },
] as const;

export const STUDENT_PROFILE_MENU_ITEMS: readonly StudentProfileItemConfig[] = [
  {
    id: "profile_overview",
    label: "Profile",
    path: "/profile",
    category: "PROFILE",
    title: "Profile",
    subtitle: "",
    isBlankFeature: true,
  },
  {
    id: "profile_evidence",
    label: "Evidence",
    path: "/profile/evidence",
    category: "PROFILE / EVIDENCE",
    title: "Evidence & Verification Engine",
    subtitle: "Upload project repositories, certifications, and code artifacts to extract validated skills.",
  },
  {
    id: "profile_badging",
    label: "Badging",
    path: "/profile/badging",
    category: "PROFILE / BADGING",
    title: "Badging",
    subtitle: "",
    isBlankFeature: true,
  },
  {
    id: "profile_settings",
    label: "Settings",
    path: "/profile/settings",
    category: "PROFILE / SETTINGS",
    title: "Settings",
    subtitle: "Manage your interface language preferences.",
    isBlankFeature: false,
  },
] as const;

export interface StudentRouteMeta {
  routeId: StudentRouteId;
  primaryCategoryId: StudentPrimaryCategoryId | null;
  secondaryTabId: StudentSecondaryTabId | null;
  profileItemId: StudentProfileRouteId | null;
  label: string;
  path: string;
  category: string;
  title: string;
  subtitle: string;
  isBlankFeature: boolean;
}

const ROUTE_META_MAP: Record<StudentRouteId, StudentRouteMeta> = (() => {
  const map = {
    overview: {
      routeId: "overview",
      primaryCategoryId: "overview",
      secondaryTabId: null,
      profileItemId: null,
      label: "Overview",
      path: "/overview",
      category: "STUDENT / OVERVIEW",
      title: "Your career, made visible.",
      subtitle:
        "Every passport skill traces to concrete evidence records, verified provenance, and deterministic matching.",
      isBlankFeature: false,
    },
  } as Record<StudentRouteId, StudentRouteMeta>;

  for (const cat of STUDENT_PRIMARY_CATEGORIES) {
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

  for (const item of STUDENT_PROFILE_MENU_ITEMS) {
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
      isBlankFeature: Boolean(item.isBlankFeature),
    };
  }

  return map;
})();

const LEGACY_TAB_TO_ROUTE: Record<string, StudentRouteId> = {
  overview: "overview",
  passport: "overview",
  "lumina-intel": "overview",
  gaps: "upskill_gaps",
  "skill-gaps": "upskill_gaps",
  "skill-gaps-goals": "upskill_gaps",
  assessments: "upskill_assessment",
  project_assessments: "upskill_assessment",
  "project-assessments": "upskill_assessment",
  "skill-assessment": "upskill_assessment",
  learning: "upskill_learning",
  "learning-hub": "upskill_learning",
  aptitude: "upskill_aptitude",
  placements: "placements_campus",
  "campus-placements": "placements_campus",
  discovery: "placements_jobs",
  "job-discovery": "placements_jobs",
  "job-opportunities": "placements_jobs",
  matches: "placements_internships",
  internships: "placements_internships",
  collaborations: "events_mentorship",
  mentorship: "events_mentorship",
  hackathons: "events_hackathons",
  teams: "events_team_formation",
  "team-formation": "events_team_formation",
  "club-connect": "events_club_connect",
  social_club_connect: "events_club_connect",
  "soft-skills": "upskill_soft_skills",
  social_soft_skills: "upskill_soft_skills",
  social: "social_feed",
  feed: "social_feed",
  network: "social_network",
  "my-network": "social_network",
  messages: "social_messages",
  evidence: "profile_evidence",
  github: "profile_evidence",
  profile: "profile_overview",
  badging: "profile_badging",
  settings: "profile_settings",
};

const PATH_TO_ROUTE: Record<string, { routeId: StudentRouteId; isRedirect: boolean }> = (() => {
  const map: Record<string, { routeId: StudentRouteId; isRedirect: boolean }> = {};

  for (const meta of Object.values(ROUTE_META_MAP)) {
    map[meta.path] = { routeId: meta.routeId, isRedirect: false };
  }

  // Root & primary category roots automatically redirect to default/first secondary tab
  map["/"] = { routeId: "overview", isRedirect: true };
  map["/upskill"] = { routeId: "upskill_gaps", isRedirect: true };
  map["/placements"] = { routeId: "placements_campus", isRedirect: true };
  map["/events"] = { routeId: "events_mentorship", isRedirect: true };
  map["/social"] = { routeId: "social_feed", isRedirect: true };
  map["/social/club-connect"] = { routeId: "events_club_connect", isRedirect: true };
  map["/social/soft-skills"] = { routeId: "upskill_soft_skills", isRedirect: true };

  // Legacy path redirects
  map["/passport"] = { routeId: "overview", isRedirect: true };
  map["/lumina-intel"] = { routeId: "overview", isRedirect: true };
  map["/gaps"] = { routeId: "upskill_gaps", isRedirect: true };
  map["/skill-gaps"] = { routeId: "upskill_gaps", isRedirect: true };
  map["/assessments"] = { routeId: "upskill_assessment", isRedirect: true };
  map["/project-assessments"] = { routeId: "upskill_assessment", isRedirect: true };
  map["/project_assessments"] = { routeId: "upskill_assessment", isRedirect: true };
  map["/learning"] = { routeId: "upskill_learning", isRedirect: true };
  map["/learning-hub"] = { routeId: "upskill_learning", isRedirect: true };
  map["/campus-placements"] = { routeId: "placements_campus", isRedirect: true };
  map["/discovery"] = { routeId: "placements_jobs", isRedirect: true };
  map["/job-discovery"] = { routeId: "placements_jobs", isRedirect: true };
  map["/matches"] = { routeId: "placements_internships", isRedirect: true };
  map["/internships"] = { routeId: "placements_internships", isRedirect: true };
  map["/collaborations"] = { routeId: "events_mentorship", isRedirect: true };
  map["/mentorship"] = { routeId: "events_mentorship", isRedirect: true };
  map["/hackathons"] = { routeId: "events_hackathons", isRedirect: true };
  map["/teams"] = { routeId: "events_team_formation", isRedirect: true };
  map["/team-formation"] = { routeId: "events_team_formation", isRedirect: true };
  map["/evidence"] = { routeId: "profile_evidence", isRedirect: true };
  map["/github"] = { routeId: "profile_evidence", isRedirect: true };

  return map;
})();

function normalizePathname(pathname: string): string {
  const clean = pathname.split("?")[0]?.split("#")[0]?.trim().toLowerCase() || "/";
  if (clean.length > 1 && clean.endsWith("/")) {
    return clean.slice(0, -1);
  }
  return clean;
}

export function getStudentRouteMeta(routeId: StudentRouteId): StudentRouteMeta {
  return ROUTE_META_MAP[routeId] ?? ROUTE_META_MAP.overview;
}

export function getPrimaryCategoryConfig(
  categoryId: StudentPrimaryCategoryId | null,
): StudentPrimaryCategoryConfig | null {
  if (!categoryId) return null;
  return STUDENT_PRIMARY_CATEGORIES.find((cat) => cat.id === categoryId) ?? null;
}

export function resolveStudentRouteFromPath(pathname: string): {
  routeId: StudentRouteId;
  canonicalPath: string;
  wasRedirected: boolean;
} {
  const normalized = normalizePathname(pathname);
  const match = PATH_TO_ROUTE[normalized];
  if (match) {
    return {
      routeId: match.routeId,
      canonicalPath: ROUTE_META_MAP[match.routeId].path,
      wasRedirected: match.isRedirect,
    };
  }
  return {
    routeId: "overview",
    canonicalPath: ROUTE_META_MAP.overview.path,
    wasRedirected: true,
  };
}

export function resolveStudentRoute(target: string): StudentRouteId {
  if (target in ROUTE_META_MAP) {
    return target as StudentRouteId;
  }
  const normalized = target.trim().toLowerCase();
  if (normalized.startsWith("/")) {
    return resolveStudentRouteFromPath(normalized).routeId;
  }
  return LEGACY_TAB_TO_ROUTE[normalized] ?? "overview";
}

export function isStudentProfileRoute(routeId: StudentRouteId): routeId is StudentProfileRouteId {
  return (
    routeId === "profile_overview" ||
    routeId === "profile_evidence" ||
    routeId === "profile_badging" ||
    routeId === "profile_settings"
  );
}

export function getStudentInitials(nameOrEmail: string): string {
  const trimmed = nameOrEmail.trim();
  if (!trimmed) return "ST";
  const source = trimmed.includes("@") ? trimmed.split("@")[0]?.trim() || "" : trimmed;
  const segments = source
    .split(/[._\-\s]+/)
    .map((segment) => segment.replace(/[^a-zA-Z0-9]/g, ""))
    .filter(Boolean);
  if (segments.length >= 2) {
    return `${segments[0][0]}${segments[1][0]}`.toUpperCase();
  }
  const alnum = source.replace(/[^a-zA-Z0-9]/g, "");
  return (alnum.slice(0, 2) || "ST").toUpperCase();
}
