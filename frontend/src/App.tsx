import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";
import { Toaster } from "sonner";
import {
  FileText,
  X,
  LogOut,
  Menu,
  Users,
  BookOpen,
  Briefcase,
  TrendingUp,
  GraduationCap,
  Building2,
  Sparkles,
  Award,
  Clock,
  Layers,
  FileSpreadsheet,
  Download,
  Video,
  Handshake,
  Bell,
} from "lucide-react";
import { useAuth } from "./auth/AuthContext";
import { useTranslation } from "react-i18next";
import { LanguageSelector } from "./localization/LanguageSelector";
import { ThemeToggle } from "./components/ThemeToggle";
import { getBrandLogoSrc } from "./components/BrandLogo";
import { StudentHeader } from "./components/navigation/StudentHeader";
import { RecruiterHeader } from "./components/navigation/RecruiterHeader";
import { SecondaryNavigationBar } from "./components/navigation/SecondaryNavigationBar";
import { StudentProfileModal } from "./components/navigation/StudentProfileModal";
import { RecruiterProfileModal } from "./components/navigation/RecruiterProfileModal";
import {
  getPrimaryCategoryConfig,
  getStudentRouteMeta,
  isStudentProfileRoute,
  resolveStudentRoute,
  resolveStudentRouteFromPath,
  type StudentProfileRouteId,
  type StudentRouteId,
  type StudentTab,
} from "./navigation/studentNavigation";
import {
  getRecruiterPrimaryCategoryConfig,
  getRecruiterRouteMeta,
  isRecruiterProfileRoute,
  resolveRecruiterRoute,
  resolveRecruiterRouteFromPath,
  type RecruiterProfileRouteId,
  type RecruiterRouteId,
  type RecruiterTab,
} from "./navigation/recruiterNavigation";
import { useTheme } from "./theme/ThemeContext";

const LandingPage = lazy(async () => ({
  default: (await import("./pages/LandingPage")).LandingPage,
}));
const PostLoginTransition = lazy(async () => ({
  default: (await import("./components/PostLoginTransition")).PostLoginTransition,
}));
const SkillPassportCopilot = lazy(async () => ({
  default: (await import("./components/SkillPassportCopilot")).SkillPassportCopilot,
}));
const RecruiterDashboard = lazy(async () => ({
  default: (await import("./pages/RecruiterDashboard")).RecruiterDashboard,
}));
const StudentDashboard = lazy(async () => ({
  default: (await import("./pages/StudentDashboard")).StudentDashboard,
}));
const AcademicianDashboard = lazy(async () => ({
  default: (await import("./pages/AcademicianDashboard")).AcademicianDashboard,
}));
const InstitutionDashboard = lazy(async () => ({
  default: (await import("./pages/InstitutionDashboard")).InstitutionDashboard,
}));

function DashboardVideoBackground() {
  return (
    <div
      aria-hidden="true"
      className="fixed inset-0 pointer-events-none z-0 bg-[var(--bg2)]"
    />
  );
}

export type { RecruiterTab, StudentTab };
export type AcademicianTab =
  | "collaboration_funding_hub"
  | "training_planner"
  | "opportunities"
  | "videos"
  | "faculty_jobs"
  | "applications"
  | "workspaces"
  | "passport"
  | "internships"
  | "proposals"
  | "mentorship_events"
  | "advising"
  | "documents"
  | "history";
export type InstitutionTab =
  | "overview"
  | "departments"
  | "cohorts"
  | "skills"
  | "internships"
  | "placements"
  | "faculty"
  | "partnerships"
  | "interventions"
  | "reports";

export function App() {
  const { t } = useTranslation();
  const { isDarkMode } = useTheme();
  const {
    session,
    userProfile,
    setUserProfile,
    signOut,
    justLoggedIn,
    completePostLoginTransition,
  } = useAuth();
  const prefersReduced = useReducedMotion();
  const [studentRoute, setStudentRoute] = useState<StudentRouteId>(() => {
    if (typeof window === "undefined") return "overview";
    const resolved = resolveStudentRouteFromPath(window.location.pathname).routeId;
    return isStudentProfileRoute(resolved) ? "overview" : resolved;
  });
  const [studentAssessmentHint, setStudentAssessmentHint] = useState<"projects" | undefined>(undefined);
  const [profileModalOpen, setProfileModalOpen] = useState<boolean>(false);
  const [profileModalSection, setProfileModalSection] = useState<StudentProfileRouteId>("profile_overview");
  const [studentRefreshTrigger, setStudentRefreshTrigger] = useState(0);
  const [recruiterRoute, setRecruiterRoute] = useState<RecruiterRouteId>(() => {
    if (typeof window === "undefined") return "overview";
    const resolved = resolveRecruiterRouteFromPath(window.location.pathname).routeId;
    return isRecruiterProfileRoute(resolved) ? "overview" : resolved;
  });
  const [recruiterProfileModalOpen, setRecruiterProfileModalOpen] = useState<boolean>(false);
  const [recruiterProfileModalSection, setRecruiterProfileModalSection] =
    useState<RecruiterProfileRouteId>("recruiter_profile");
  const [academicianTab, setAcademicianTab] = useState<AcademicianTab>("opportunities");
  const [institutionTab, setInstitutionTab] = useState<InstitutionTab>("overview");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);

  const openProfileModal = useCallback((section: StudentProfileRouteId) => {
    setProfileModalSection(section);
    setProfileModalOpen(true);
  }, []);

  const openRecruiterProfileModal = useCallback((section: RecruiterProfileRouteId) => {
    setRecruiterProfileModalSection(section);
    setRecruiterProfileModalOpen(true);
  }, []);

  const navigateStudent = useCallback((target: StudentTab | string) => {
    const nextRoute = resolveStudentRoute(target);
    if (isStudentProfileRoute(nextRoute)) {
      setProfileModalSection(nextRoute);
      setProfileModalOpen(true);
      return;
    }
    const meta = getStudentRouteMeta(nextRoute);
    setStudentAssessmentHint(target === "project_assessments" ? "projects" : undefined);
    setStudentRoute(nextRoute);
    if (typeof window !== "undefined" && window.location.pathname !== meta.path) {
      window.history.pushState({ studentRoute: nextRoute }, "", meta.path);
    }
  }, []);

  const navigateRecruiter = useCallback((target: RecruiterTab | string) => {
    const nextRoute = resolveRecruiterRoute(target);
    if (isRecruiterProfileRoute(nextRoute)) {
      setRecruiterProfileModalSection(nextRoute);
      setRecruiterProfileModalOpen(true);
      return;
    }
    const meta = getRecruiterRouteMeta(nextRoute);
    setRecruiterRoute(nextRoute);
    if (typeof window !== "undefined" && window.location.pathname !== meta.path) {
      window.history.pushState({ recruiterRoute: nextRoute }, "", meta.path);
    }
  }, []);

  const handleSignOut = useCallback(() => {
    setProfileModalOpen(false);
    setRecruiterProfileModalOpen(false);
    signOut();
    if (typeof window !== "undefined" && window.location.pathname !== "/") {
      window.history.replaceState({}, "", "/");
    }
  }, [signOut]);

  // Synchronize student URL path, redirects, and default post-login landing page
  useEffect(() => {
    if (typeof window === "undefined" || session?.role !== "student") return;

    if (justLoggedIn) {
      setStudentRoute("overview");
      setStudentAssessmentHint(undefined);
      setProfileModalOpen(false);
      if (window.location.pathname !== "/overview") {
        window.history.replaceState({ studentRoute: "overview" }, "", "/overview");
      }
      return;
    }

    const resolved = resolveStudentRouteFromPath(window.location.pathname);
    if (isStudentProfileRoute(resolved.routeId)) {
      setProfileModalSection(resolved.routeId);
      setProfileModalOpen(true);
      setStudentRoute("overview");
      if (window.location.pathname !== "/overview") {
        window.history.replaceState({ studentRoute: "overview" }, "", "/overview");
      }
      return;
    }

    setStudentRoute(resolved.routeId);
    if (resolved.wasRedirected && window.location.pathname !== resolved.canonicalPath) {
      window.history.replaceState({ studentRoute: resolved.routeId }, "", resolved.canonicalPath);
    }
  }, [session?.role, justLoggedIn]);

  // Support browser back/forward navigation for Student Portal routes
  useEffect(() => {
    if (typeof window === "undefined" || session?.role !== "student") return;

    const handlePopState = () => {
      const resolved = resolveStudentRouteFromPath(window.location.pathname);
      setStudentAssessmentHint(undefined);
      if (isStudentProfileRoute(resolved.routeId)) {
        setProfileModalSection(resolved.routeId);
        setProfileModalOpen(true);
        setStudentRoute("overview");
        window.history.replaceState({ studentRoute: "overview" }, "", "/overview");
        return;
      }
      setStudentRoute(resolved.routeId);
      if (resolved.wasRedirected && window.location.pathname !== resolved.canonicalPath) {
        window.history.replaceState({ studentRoute: resolved.routeId }, "", resolved.canonicalPath);
      }
    };

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [session?.role]);

  // Synchronize recruiter URL path, redirects, and default post-login landing page
  useEffect(() => {
    if (typeof window === "undefined" || session?.role !== "recruiter") return;

    if (justLoggedIn) {
      setRecruiterRoute("overview");
      setRecruiterProfileModalOpen(false);
      if (window.location.pathname !== "/overview") {
        window.history.replaceState({ recruiterRoute: "overview" }, "", "/overview");
      }
      return;
    }

    const resolved = resolveRecruiterRouteFromPath(window.location.pathname);
    if (isRecruiterProfileRoute(resolved.routeId)) {
      setRecruiterProfileModalSection(resolved.routeId);
      setRecruiterProfileModalOpen(true);
      setRecruiterRoute("overview");
      if (window.location.pathname !== "/overview") {
        window.history.replaceState({ recruiterRoute: "overview" }, "", "/overview");
      }
      return;
    }

    setRecruiterRoute(resolved.routeId);
    if (resolved.wasRedirected && window.location.pathname !== resolved.canonicalPath) {
      window.history.replaceState({ recruiterRoute: resolved.routeId }, "", resolved.canonicalPath);
    }
  }, [session?.role, justLoggedIn]);

  // Support browser back/forward navigation for Recruiter Portal routes
  useEffect(() => {
    if (typeof window === "undefined" || session?.role !== "recruiter") return;

    const handlePopState = () => {
      const resolved = resolveRecruiterRouteFromPath(window.location.pathname);
      if (isRecruiterProfileRoute(resolved.routeId)) {
        setRecruiterProfileModalSection(resolved.routeId);
        setRecruiterProfileModalOpen(true);
        setRecruiterRoute("overview");
        window.history.replaceState({ recruiterRoute: "overview" }, "", "/overview");
        return;
      }
      setRecruiterRoute(resolved.routeId);
      if (resolved.wasRedirected && window.location.pathname !== resolved.canonicalPath) {
        window.history.replaceState({ recruiterRoute: resolved.routeId }, "", resolved.canonicalPath);
      }
    };

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [session?.role]);

  // Ensure every tab change automatically scrolls to the top of the viewport
  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
  }, [studentRoute, recruiterRoute, academicianTab, institutionTab]);

  const [isAssessmentFullscreen, setIsAssessmentFullscreen] = useState(false);

  useEffect(() => {
    const handleAssessmentState = (e: Event) => {
      const detail = (e as CustomEvent<{ active?: boolean }>).detail;
      setIsAssessmentFullscreen(Boolean(detail?.active));
    };
    window.addEventListener("assessment-fullscreen-active", handleAssessmentState);
    return () => {
      window.removeEventListener("assessment-fullscreen-active", handleAssessmentState);
    };
  }, []);

  if (!session) {
    return (
      <Suspense fallback={<div className="min-h-screen bg-[var(--bg2)]" />}>
        <LandingPage />
      </Suspense>
    );
  }

  // Show the post-login welcome transition animation before the dashboard
  if (justLoggedIn) {
    return (
      <Suspense fallback={<div className="min-h-screen bg-[var(--bg2)]" />}>
        <PostLoginTransition
          role={session.role}
          userEmail={session.email}
          onComplete={completePostLoginTransition}
        />
      </Suspense>
    );
  }

  const isStudent = session.role === "student";
  const isRecruiter = session.role === "recruiter";
  const isAcademician = session.role === "academician";
  const isInstitution = session.role === "institution";

  // 12 Faculty / Academician Portal navigation tabs
  const academicianNavItems: { id: AcademicianTab; label: string; icon: React.ReactNode }[] = [
    { id: "collaboration_funding_hub", label: "Collaboration & Funding", icon: <Handshake className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "training_planner", label: "Training Planner", icon: <Award className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "opportunities", label: "Opportunities", icon: <Briefcase className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "videos", label: "Video Lectures", icon: <Video className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "faculty_jobs", label: "Faculty Openings & Interviews", icon: <Building2 className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "applications", label: "My Applications", icon: <FileText className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "workspaces", label: "Workspaces", icon: <Layers className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "passport", label: "Academic Passport", icon: <GraduationCap className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "internships", label: "Industrial Training", icon: <Building2 className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "proposals", label: "R&D & Grants", icon: <Sparkles className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "mentorship_events", label: "Mentorship & Events", icon: <Users className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "advising", label: "Project Advising", icon: <Award className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "documents", label: "Vault Documents", icon: <BookOpen className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "history", label: "History & Outcomes", icon: <Clock className="h-4 w-4 shrink-0" aria-hidden="true" /> },
  ];

  // 10 University / Institution Intelligence navigation tabs
  const institutionNavItems: { id: InstitutionTab; label: string; icon: React.ReactNode }[] = [
    { id: "overview", label: "Executive Overview", icon: <Building2 className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "departments", label: "Department Drill-Down", icon: <FileSpreadsheet className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "cohorts", label: "Cohorts & At-Risk", icon: <Users className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "skills", label: "Skill & Curriculum Gap", icon: <TrendingUp className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "internships", label: "Internship Funnel", icon: <Briefcase className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "placements", label: "Placement Outcomes", icon: <Award className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "faculty", label: "Faculty & Masterclasses", icon: <GraduationCap className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "partnerships", label: "Corporate Partnerships", icon: <Layers className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "interventions", label: "Action Plans", icon: <Sparkles className="h-4 w-4 shrink-0" aria-hidden="true" /> },
    { id: "reports", label: "Institutional Reports", icon: <Download className="h-4 w-4 shrink-0" aria-hidden="true" /> },
  ];

  const currentTabName = isStudent
    ? studentRoute
    : isRecruiter
    ? recruiterRoute
    : isAcademician
    ? academicianTab
    : institutionTab;

  const studentRouteMeta = isStudent ? getStudentRouteMeta(studentRoute) : null;
  const studentActiveCategory = studentRouteMeta
    ? getPrimaryCategoryConfig(studentRouteMeta.primaryCategoryId)
    : null;
  const studentSecondaryTabs = studentActiveCategory?.secondaryTabs ?? [];

  const recruiterRouteMeta = isRecruiter ? getRecruiterRouteMeta(recruiterRoute) : null;
  const recruiterActiveCategory = recruiterRouteMeta
    ? getRecruiterPrimaryCategoryConfig(recruiterRouteMeta.primaryCategoryId)
    : null;
  const recruiterSecondaryTabs = recruiterActiveCategory?.secondaryTabs ?? [];

  const activeNavItems: { id: string; label: string; icon: React.ReactNode }[] = isAcademician
    ? academicianNavItems
    : isInstitution
    ? institutionNavItems
    : [];

  const handleSelectNavItem = (id: string) => {
    if (isAcademician) setAcademicianTab(id as AcademicianTab);
    else if (isInstitution) setInstitutionTab(id as InstitutionTab);
    setMobileMenuOpen(false);
  };

  return (
    <div className="app-shell min-h-screen relative flex flex-col bg-[var(--bg2)] text-[var(--text-primary)] font-sans">
      {/* Shared Full-Viewport Background Layer */}
      {!isAssessmentFullscreen && <DashboardVideoBackground />}

      {/* Toast Notifications */}
      <Toaster
        position={isDarkMode ? "bottom-right" : "bottom-left"}
        theme={isDarkMode ? "dark" : "light"}
        closeButton
        toastOptions={
          isDarkMode
            ? {
                style: {
                  background: "#050505",
                  border: "1px solid #303030",
                  color: "#E8E6E3",
                },
              }
            : {
                style: {
                  background: "#FFFFFF",
                  border: "1px solid #D8C6B9",
                  color: "#2B1A14",
                },
              }
        }
      />

      {/* Top Horizontal Navigation Bar (BG1 Metallic Copper in Light Mode, Blackened Metallic Copper in Dark Mode) */}
      {!isAssessmentFullscreen && isStudent && (
        <StudentHeader
          email={session.email}
          fullName={userProfile?.full_name}
          profilePictureUrl={userProfile?.profile_picture_url}
          role={session.role}
          token={session.access_token}
          activeRoute={studentRoute}
          activeProfileModalSection={profileModalOpen ? profileModalSection : null}
          onNavigate={navigateStudent}
          onOpenProfileModal={openProfileModal}
          onSignOut={handleSignOut}
          signOutLabel={t("common.signOut")}
          isDarkMode={isDarkMode}
        />
      )}

      {!isAssessmentFullscreen && isRecruiter && (
        <RecruiterHeader
          email={session.email}
          fullName={userProfile?.full_name}
          companyName={userProfile?.company_name}
          profilePictureUrl={userProfile?.profile_picture_url}
          role={session.role}
          activeRoute={recruiterRoute}
          activeProfileModalSection={recruiterProfileModalOpen ? recruiterProfileModalSection : null}
          onNavigate={navigateRecruiter}
          onOpenProfileModal={openRecruiterProfileModal}
          onSignOut={handleSignOut}
          signOutLabel={t("common.signOut")}
          isDarkMode={isDarkMode}
        />
      )}

      {!isAssessmentFullscreen && !isStudent && !isRecruiter && (
        <header
          style={{ background: "var(--bg1)" }}
          className={`lumina-header sticky top-0 z-40 w-full transition-colors ${
            isDarkMode
              ? "border-b border-[#63331C] text-[#E8E6E3]"
              : "border-b-[1.5px] border-[#955025] text-[#2B1A14]"
          }`}
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            {/* Primary Top Row: Branding Left, Utility Controls & Profile Right */}
            <div className="flex items-center justify-between gap-3 py-3">
              <div className="flex items-center gap-3 min-w-0">
                <a href="/" className="flex items-center gap-2.5 min-w-0 shrink-0">
                  <div
                    className={`h-9 w-9 shrink-0 flex items-center justify-center p-0.5 overflow-hidden ${
                      isDarkMode
                        ? "rounded-full border bg-[#100905] border-[#24150D]"
                        : "bg-transparent"
                    }`}
                  >
                    <img
                      src={getBrandLogoSrc(isDarkMode)}
                      alt="Lumina Intel Logo"
                      className="h-full w-full object-contain bg-transparent"
                    />
                  </div>
                  <div className="leading-tight">
                    <span className={`text-[15px] font-extrabold tracking-tight block ${isDarkMode ? "text-[#E8E6E3]" : "text-[#2B1A14]"}`}>
                      LUMINA INTEL
                    </span>
                    <span className={`text-[10px] font-mono uppercase tracking-widest font-semibold block ${isDarkMode ? "text-[#C8C4C0]" : "text-[#2B1A14]"}`}>
                      {session.role}
                    </span>
                  </div>
                </a>
              </div>

              {/* Right Controls: Language, Notifications, Theme Toggle, Profile & Sign Out */}
              <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
                <LanguageSelector compact />

                {/* Notifications Popover Trigger */}
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setNotificationsOpen((prev) => !prev)}
                    aria-label="Workspace notifications"
                    aria-expanded={notificationsOpen}
                    className={`relative inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors cursor-pointer ${
                      isDarkMode
                        ? "border-[#24150D] bg-[#100905] text-[#A66B46] hover:bg-[#0A0A0A] hover:text-[#E8E6E3]"
                        : "border-[#955025]/40 bg-[#FFFFFF]/90 text-[#2B1A14] hover:bg-[#F8F3EE]"
                    }`}
                  >
                    <Bell className="h-4 w-4" aria-hidden="true" />
                    <span
                      className={`absolute top-1.5 right-1.5 h-1.5 w-1.5 rounded-full ${
                        isDarkMode ? "bg-[#A66B46]" : "bg-[#955025]"
                      }`}
                      aria-hidden="true"
                    />
                  </button>

                  {notificationsOpen && (
                    <div
                      role="menu"
                      aria-label="Workspace notifications"
                      className={`lumina-elevated absolute right-0 mt-2 w-72 rounded-xl border p-3.5 z-50 ${
                        isDarkMode
                          ? "border-[#303030] bg-[#050505] text-[#E8E6E3]"
                          : "border-[#D8C6B9] bg-[#FFFFFF] text-[#2B1A14]"
                      }`}
                    >
                      <div className="flex items-center justify-between pb-2 mb-2 border-b border-[var(--border)]">
                        <span className="font-mono text-[11px] uppercase tracking-wider text-[var(--accent-light)] font-semibold">
                          Workspace Status
                        </span>
                        <button
                          type="button"
                          onClick={() => setNotificationsOpen(false)}
                          className="text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                          aria-label="Close notifications"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                        Signed in as <span className="font-medium text-[var(--text-primary)]">{session.email}</span> ({session.role}). Active view:{" "}
                        <span className="font-mono text-[var(--accent-light)]">{currentTabName}</span>.
                      </p>
                    </div>
                  )}
                </div>

                <ThemeToggle />

                {/* Profile Pill & Sign Out */}
                <div
                  className={`hidden sm:flex items-center gap-2 rounded-lg border px-2.5 py-1 ${
                    isDarkMode ? "border-[#303030] bg-[#050505] text-[#E8E6E3]" : "border-[#955025]/40 bg-[#FFFFFF]/90 text-[#2B1A14]"
                  }`}
                >
                  <div className="max-w-[140px] truncate text-xs font-medium text-[var(--text-primary)]" title={session.email}>
                    {session.email}
                  </div>
                  <button
                    type="button"
                    onClick={signOut}
                    title={t("common.signOut")}
                    aria-label={t("common.signOut")}
                    className={`p-1 rounded transition-colors cursor-pointer ${
                      isDarkMode ? "text-[#C8C4C0] hover:text-[#F87171] hover:bg-[#0A0A0A]" : "text-[#2B1A14] hover:text-[#B91C1C] hover:bg-[#F8F3EE]"
                    }`}
                  >
                    <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>

                {/* Mobile Menu Button */}
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen((prev) => !prev)}
                  aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
                  aria-expanded={mobileMenuOpen}
                  className={`md:hidden inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors cursor-pointer ${
                    isDarkMode
                      ? "border-[#303030] bg-[#050505] text-[#E8E6E3] hover:bg-[#0A0A0A]"
                      : "border-[#955025]/40 bg-[#FFFFFF]/90 text-[#2B1A14] hover:bg-[#F8F3EE]"
                  }`}
                >
                  {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {/* Horizontal Navigation Tabs (Desktop & Tablet) */}
            {activeNavItems.length > 0 && (
              <nav
                aria-label="Primary workspace navigation"
                className="hidden md:flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-2.5 pt-1"
              >
                {activeNavItems.map((item) => {
                  const isActive = currentTabName === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleSelectNavItem(item.id)}
                      aria-current={isActive ? "page" : undefined}
                      className={`inline-flex shrink-0 items-center gap-2 rounded-lg px-3 py-1.5 text-[13px] font-medium whitespace-nowrap transition-colors duration-150 cursor-pointer ${
                        isActive
                          ? isDarkMode
                            ? "nav-tab-active bg-[#000000] border border-[#63331C] text-[#E8E6E3] font-semibold"
                            : "nav-tab-active bg-[#2B1A14] text-[#FFFFFF] font-semibold"
                          : isDarkMode
                          ? "border border-transparent text-[#C8C4C0] hover:bg-black/25 hover:text-[#E8E6E3]"
                          : "text-[#2B1A14] hover:bg-[#2B1A14]/10"
                      }`}
                    >
                      <span
                        className={`shrink-0 ${
                          isActive
                            ? isDarkMode
                              ? "text-[#E8E6E3]"
                              : "text-[#FFFFFF]"
                            : isDarkMode
                            ? "text-[#A6A6A6]"
                            : "text-[#2B1A14]"
                        }`}
                      >
                        {item.icon}
                      </span>
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </nav>
            )}

            {/* Responsive Mobile Navigation Drawer */}
            {mobileMenuOpen && (
              <div
                className={`md:hidden border-t py-3 space-y-2 ${
                  isDarkMode ? "border-[#63331C] bg-[#050505] rounded-b-xl px-2 mb-2" : "border-[#955025]/40 bg-[#FFFFFF] rounded-b-xl px-2 mb-2"
                }`}
              >
                <div className="grid grid-cols-1 gap-1 max-h-[60vh] overflow-y-auto">
                  {activeNavItems.map((item) => {
                    const isActive = currentTabName === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => handleSelectNavItem(item.id)}
                        aria-current={isActive ? "page" : undefined}
                        className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium text-left transition-colors cursor-pointer ${
                          isActive
                            ? isDarkMode
                              ? "nav-tab-active bg-[#000000] border border-[#63331C] text-[#E8E6E3] font-semibold"
                              : "nav-tab-active bg-[#2B1A14] text-[#FFFFFF] font-semibold"
                            : isDarkMode
                            ? "text-[#C8C4C0] hover:bg-[#0A0A0A] hover:text-[#E8E6E3]"
                            : "text-[#2B1A14] hover:bg-[#F8F3EE]"
                        }`}
                      >
                        <span className={isActive ? (isDarkMode ? "text-[#E8E6E3]" : "text-[#FFFFFF]") : isDarkMode ? "text-[#A66B46]" : "text-[#955025]"}>
                          {item.icon}
                        </span>
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </div>

                <div className="flex items-center justify-between gap-2 pt-2 border-t border-[var(--border)]">
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-[var(--text-primary)] truncate">{session.email}</div>
                    <div className="font-mono text-[10px] uppercase text-[var(--accent-light)]">{session.role}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={signOut}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--error)] cursor-pointer"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      <span>{t("common.signOut")}</span>
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>
        </header>
      )}

      {/* Main Content Area (BG2 #000000 in Dark Mode) */}
      <div className="lumina-main relative z-10 flex-1 flex flex-col min-w-0">
        {/* Persistent Secondary Navigation Bar in Lower Content Section (Hidden on Overview and Profile routes) */}
        {!isAssessmentFullscreen && isStudent && studentSecondaryTabs.length > 0 && (
          <AnimatePresence initial={false}>
            <motion.div
              key={studentActiveCategory?.id}
              initial={prefersReduced ? false : { opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={prefersReduced ? { opacity: 0 } : { opacity: 0, y: -4 }}
              transition={{ duration: 0.16, ease: "easeOut" }}
            >
              <SecondaryNavigationBar
                tabs={studentSecondaryTabs}
                activeTabId={studentRouteMeta?.secondaryTabId ?? null}
                onSelect={(tabId) => navigateStudent(tabId)}
                isDarkMode={isDarkMode}
                ariaLabel={`${studentActiveCategory?.label ?? ""} secondary navigation`}
                layoutGroupId="student-secondary-tab-underline"
              />
            </motion.div>
          </AnimatePresence>
        )}

        {!isAssessmentFullscreen && isRecruiter && recruiterSecondaryTabs.length > 0 && (
          <AnimatePresence initial={false}>
            <motion.div
              key={recruiterActiveCategory?.id}
              initial={prefersReduced ? false : { opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={prefersReduced ? { opacity: 0 } : { opacity: 0, y: -4 }}
              transition={{ duration: 0.16, ease: "easeOut" }}
            >
              <SecondaryNavigationBar
                tabs={recruiterSecondaryTabs}
                activeTabId={recruiterRouteMeta?.secondaryTabId ?? null}
                onSelect={(tabId) => navigateRecruiter(tabId)}
                isDarkMode={isDarkMode}
                ariaLabel={`${recruiterActiveCategory?.label ?? ""} secondary navigation`}
                layoutGroupId="recruiter-secondary-tab-underline"
              />
            </motion.div>
          </AnimatePresence>
        )}

        {/* Content Body */}
        <main className={isAssessmentFullscreen ? "flex-1 w-full p-0 m-0" : "flex-1 p-4 sm:p-6 lg:p-10 w-full max-w-7xl mx-auto animate-fade-rise"}>
          <AnimatePresence mode="wait">
            <motion.div
              key={currentTabName}
              initial={prefersReduced || isAssessmentFullscreen ? { opacity: 1 } : { opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={prefersReduced || isAssessmentFullscreen ? { opacity: 1 } : { opacity: 0, y: -8 }}
              transition={{ duration: 0.25, ease: "easeOut" }}
            >
              {isStudent ? (
                <Suspense
                  fallback={
                    <div className="flex flex-col items-center justify-center py-24 text-center font-mono text-xs text-[var(--text-muted)]">
                      <div className="h-6 w-6 animate-spin rounded-full border-2 border-[var(--border)] border-t-[var(--accent)] mb-3" />
                      Loading Student Dossier...
                    </div>
                  }
                >
                  <StudentDashboard
                    token={session.access_token}
                    studentId={userProfile?.id}
                    activeTab={studentAssessmentHint ? "project_assessments" : studentRoute}
                    onNavigateTab={navigateStudent}
                    refreshTrigger={studentRefreshTrigger}
                  />
                </Suspense>
              ) : isRecruiter ? (
                <Suspense
                  fallback={
                    <div className="flex flex-col items-center justify-center py-24 text-center font-mono text-xs text-[var(--text-muted)]">
                      <div className="h-6 w-6 animate-spin rounded-full border-2 border-[var(--border)] border-t-[var(--accent)] mb-3" />
                      Loading Recruiter Workspace...
                    </div>
                  }
                >
                  <RecruiterDashboard token={session.access_token} activeTab={recruiterRoute} onSelectTab={navigateRecruiter} />
                </Suspense>
              ) : isAcademician ? (
                <Suspense
                  fallback={
                    <div className="flex flex-col items-center justify-center py-24 text-center font-mono text-xs text-[var(--text-muted)]">
                      <div className="h-6 w-6 animate-spin rounded-full border-2 border-[var(--border)] border-t-[var(--accent)] mb-3" />
                      Loading Academician Portal...
                    </div>
                  }
                >
                  <AcademicianDashboard
                    token={session.access_token}
                    activeTab={academicianTab}
                    onTabChange={setAcademicianTab}
                  />
                </Suspense>
              ) : isInstitution ? (
                <Suspense
                  fallback={
                    <div className="flex flex-col items-center justify-center py-24 text-center font-mono text-xs text-[var(--text-muted)]">
                      <div className="h-6 w-6 animate-spin rounded-full border-2 border-[var(--border)] border-t-[var(--accent)] mb-3" />
                      Loading University Intelligence...
                    </div>
                  }
                >
                  <InstitutionDashboard
                    token={session.access_token}
                    activeTab={institutionTab}
                    onTabChange={setInstitutionTab}
                  />
                </Suspense>
              ) : (
                <section className="border border-[var(--border)] bg-[var(--surface)] p-8 rounded-[12px] text-[var(--text-primary)]">
                  <h1 className="text-2xl font-normal text-[var(--text-primary)]" style={{ fontFamily: "var(--font-display)" }}>
                    Administrator Access
                  </h1>
                  <p className="mt-2 text-xs text-[var(--text-secondary)] font-sans">
                    Administrative taxonomy and fairness controls remain server-authorized endpoints.
                  </p>
                </section>
              )}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>

      {/* Centralized Student Profile Modal (75vw x 75vh Glassmorphism Workspace) */}
      {!isAssessmentFullscreen && isStudent && (
        <StudentProfileModal
          open={profileModalOpen}
          section={profileModalSection}
          token={session.access_token}
          email={session.email}
          role={session.role}
          userProfile={userProfile}
          onUserProfileUpdated={setUserProfile}
          onSelectSection={setProfileModalSection}
          onClose={() => setProfileModalOpen(false)}
          onSignOut={handleSignOut}
          signOutLabel={t("common.signOut")}
          onDataChanged={() => setStudentRefreshTrigger((v) => v + 1)}
        />
      )}

      {/* Centralized Recruiter Profile Modal (75vw x 75vh Glassmorphism Workspace) */}
      {!isAssessmentFullscreen && isRecruiter && (
        <RecruiterProfileModal
          open={recruiterProfileModalOpen}
          section={recruiterProfileModalSection}
          token={session.access_token}
          email={session.email}
          role={session.role}
          userProfile={userProfile}
          onUserProfileUpdated={setUserProfile}
          onSelectSection={setRecruiterProfileModalSection}
          onClose={() => setRecruiterProfileModalOpen(false)}
          onSignOut={handleSignOut}
          signOutLabel={t("common.signOut")}
        />
      )}

      {/* Floating Bottom-Right Copilot Assistant */}
      {!isAssessmentFullscreen && (isStudent || isRecruiter) && (
        <Suspense fallback={null}>
          <SkillPassportCopilot
            token={session.access_token}
            showMessagesButton={isStudent}
            onNavigate={(tab: string) => {
              if (isStudent) navigateStudent(tab);
              else if (isRecruiter) navigateRecruiter(tab);
            }}
          />
        </Suspense>
      )}
    </div>
  );
}
