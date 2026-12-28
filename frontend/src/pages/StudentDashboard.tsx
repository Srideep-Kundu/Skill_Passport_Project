import { useCallback, useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { ShieldCheck, RefreshCw } from "lucide-react";
import { ApiError, api } from "../api";
import type {
  Passport,
  StudentMatch,
  CandidateProfile,
  Application,
  JobDiscovery,
  AutomationQueueItem,
} from "../api";
import { ErrorState } from "../components/AsyncState";
import { EvidenceUpload } from "./EvidenceUpload";
import { DigiLockerVerification } from "../components/DigiLockerVerification";
import { EvidenceLifecycle } from "../components/EvidenceLifecycle";
import { ExternalJobs } from "../components/ExternalJobs";
import { lazy, Suspense } from "react";
import { SkillBadge } from "../components/SkillBadge";
import { LanguageSelector } from "../localization/LanguageSelector";
import { EditorialPageHeader, MetricReadout, LiquidGlassButton } from "../components/ui/EditorialPrimitives";
import {
  getStudentRouteMeta,
  resolveStudentRoute,
  type StudentTab,
} from "../navigation/studentNavigation";
import { useTheme } from "../theme/ThemeContext";
import { LiquidEmberCanvas } from "../components/ui/LiquidEmberCanvas";

const InternshipMatches = lazy(async () => ({
  default: (await import("../components/InternshipMatches")).InternshipMatches,
}));
const ResumeIntelligence = lazy(async () => ({
  default: (await import("../components/ResumeIntelligence")).ResumeIntelligence,
}));
const LinkedInIntelligence = lazy(async () => ({
  default: (await import("../components/LinkedInIntelligence")).LinkedInIntelligence,
}));
const UnifiedCandidateProfile = lazy(async () => ({
  default: (await import("../components/UnifiedCandidateProfile")).UnifiedCandidateProfile,
}));
const GitHubVerification = lazy(async () => ({
  default: (await import("./GitHubVerification")).GitHubVerification,
}));
const TeamSuggestions = lazy(async () => ({
  default: (await import("./TeamSuggestions")).TeamSuggestions,
}));
const SkillGapAnalyzer = lazy(async () => ({
  default: (await import("../components/SkillGapAnalyzer")).SkillGapAnalyzer,
}));
const SkillAssessments = lazy(async () => ({
  default: (await import("../components/SkillAssessments")).SkillAssessments,
}));
const LearningHub = lazy(async () => ({
  default: (await import("../components/LearningHub")).LearningHub,
}));
const PlacementDrives = lazy(async () => ({
  default: (await import("../components/PlacementDrives")).PlacementDrives,
}));
const CollaborationHub = lazy(async () => ({
  default: (await import("../components/CollaborationHub")).CollaborationHub,
}));
const SocialWorkspace = lazy(async () => ({
  default: (await import("../components/social/SocialWorkspace")).SocialWorkspace,
}));

export function StudentDashboard({
  token,
  studentId,
  activeTab = "overview",
  onNavigateTab,
  refreshTrigger = 0,
}: {
  token: string;
  studentId?: string;
  activeTab?: StudentTab;
  onNavigateTab?: (tab: StudentTab) => void;
  refreshTrigger?: number;
}) {
  const { isDarkMode } = useTheme();
  const [passport, setPassport] = useState<Passport | null>(null);
  const [matches, setMatches] = useState<StudentMatch[] | null>(null);
  const [candidateProfile, setCandidateProfile] = useState<CandidateProfile | null>(null);
  const [applications, setApplications] = useState<Application[]>([]);
  const [queueItems, setQueueItems] = useState<AutomationQueueItem[]>([]);
  const [discoveries, setDiscoveries] = useState<JobDiscovery[]>([]);
  const [recruiterConsent, setRecruiterConsent] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [resolvedStudentId, setResolvedStudentId] = useState<string>(studentId || "");

  const [evidenceRefresh, setEvidenceRefresh] = useState(0);

  useEffect(() => {
    if (studentId) {
      setResolvedStudentId(studentId);
    }
  }, [studentId]);

  useEffect(() => {
    const route = resolveStudentRoute(activeTab);
    if (!studentId && !resolvedStudentId && route.startsWith("social_")) {
      api.getMe(token).then((me) => setResolvedStudentId(me.id)).catch(() => undefined);
    }
  }, [activeTab, resolvedStudentId, studentId, token]);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [
        nextPassport,
        nextMatchPage,
        nextConsent,
        nextProfile,
        nextApps,
        nextQueue,
        nextDiscoveries,
      ] = await Promise.all([
        api.passport(token).catch(() => null),
        api.studentMatches(token).catch(() => ({ items: [] })),
        api.recruiterEvidenceConsent(token).catch(() => ({ recruiter_evidence_consent: false })),
        api.candidateProfile(token).catch(() => null),
        api.applications(token).catch(() => ({ items: [] })),
        api.automationReviewQueue(token).catch(() => ({ items: [] })),
        api.jobDiscoveries(token).catch(() => ({ items: [] })),
      ]);

      if (nextPassport) setPassport(nextPassport);
      setMatches(Array.isArray(nextMatchPage?.items) ? nextMatchPage.items : []);
      setRecruiterConsent(!!nextConsent?.recruiter_evidence_consent);
      if (nextProfile) setCandidateProfile(nextProfile);
      setApplications(Array.isArray(nextApps?.items) ? nextApps.items : []);
      setQueueItems(Array.isArray(nextQueue?.items) ? nextQueue.items : []);
      setDiscoveries(Array.isArray(nextDiscoveries?.items) ? nextDiscoveries.items : []);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Dashboard data could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadData();
    if (refreshTrigger > 0) {
      setEvidenceRefresh((v) => v + 1);
    }
  }, [loadData, refreshTrigger]);

  const [recomputingInternshipMatches, setRecomputingInternshipMatches] = useState(false);

  async function handleRecomputeInternshipMatches() {
    try {
      setRecomputingInternshipMatches(true);
      setError(null);
      await api.recomputeStudentMatches(token);
      await loadData();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Matches could not be recomputed.");
    } finally {
      setRecomputingInternshipMatches(false);
    }
  }

  async function toggleConsent() {
    setError(null);
    try {
      const next = await api.setRecruiterEvidenceConsent(!recruiterConsent, token);
      setRecruiterConsent(next.recruiter_evidence_consent);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Evidence consent could not be updated.");
    }
  }

  if (error && !passport && !loading) {
    return <ErrorState message={error} onRetry={() => void loadData()} />;
  }

  if (loading) {
    return <DashboardSkeleton />;
  }

  const completeness = candidateProfile?.profile_completeness;
  const completenessChecks = [
    { label: "Active Resume", ok: !!completeness?.has_active_resume },
    { label: "Project Evidence", ok: !!completeness?.has_project_evidence },
    { label: "Verified Evidence", ok: !!completeness?.has_verified_evidence },
    { label: "Evidence-Backed Skills", ok: !!completeness?.has_evidence_backed_skills },
    { label: "GitHub Linked", ok: !!completeness?.has_github_identity },
  ];
  const passedCount = completenessChecks.filter((c) => c.ok).length;
  const completenessPercent = Math.round((passedCount / completenessChecks.length) * 100);

  const allSkills = passport?.skills ?? [];
  const totalSkillsCount = allSkills.length;
  const verifiedSkillsCount = allSkills.filter((s) => s.verification_tier === "verified").length;
  const verifiedRatio = totalSkillsCount ? Math.round((verifiedSkillsCount / totalSkillsCount) * 100) : 0;

  const allMatchesList = matches ?? [];
  const strongMatchesCount = allMatchesList.filter((m) => m.final_score >= 0.7).length;
  const topMatchScore = allMatchesList.length
    ? Math.round(Math.max(...allMatchesList.map((m) => m.final_score)) * 100)
    : 0;

  const pendingReviewsCount = applications.filter((a) => a.status === "approval_pending").length + queueItems.length;

  const categoryMap: Record<string, { total: number; verified: number }> = {};
  allSkills.forEach((s) => {
    const cat = s.canonical_name.split(" ")[0] || "General";
    if (!categoryMap[cat]) categoryMap[cat] = { total: 0, verified: 0 };
    categoryMap[cat].total += 1;
    if (s.verification_tier === "verified") categoryMap[cat].verified += 1;
  });
  const skillStrengthData = Object.entries(categoryMap).slice(0, 6).map(([name, data]) => ({
    name,
    total: data.total,
    verified: data.verified,
  }));

  const matchChartData = allMatchesList.slice(0, 5).map((m) => ({
    name: m.internship_title.length > 16 ? `${m.internship_title.slice(0, 14)}...` : m.internship_title,
    Exact: Math.round(m.deterministic_score * 100),
    Semantic: Math.round(m.semantic_score * 100),
    Bonus: Math.round(m.verification_bonus * 100),
  }));

  const resolvedRoute = resolveStudentRoute(activeTab);
  const routeMeta = getStudentRouteMeta(resolvedRoute);

  if (routeMeta.isBlankFeature) {
    return (
      <section
        data-testid={`blank-feature-${resolvedRoute}`}
        aria-label={routeMeta.label}
        className="min-h-[420px] w-full"
      />
    );
  }

  return (
    <div className="relative w-full space-y-8">
      {/* Global Editorial Page Header (Dark Mode or non-Overview tabs) */}
      {(isDarkMode || resolvedRoute !== "overview") && (
      <EditorialPageHeader
        category={routeMeta.category}
        title={routeMeta.title}
        subtitle={routeMeta.subtitle}
        lastUpdated="Active Compute"
        action={
          !resolvedRoute.startsWith("social_") ? (
            <button
              type="button"
              onClick={() => void toggleConsent()}
              className={`inline-flex items-center gap-2 rounded-full px-4 py-2 font-mono text-xs border transition-all cursor-pointer ${recruiterConsent
                  ? "border-[#4F6F5A]/40 bg-[rgba(79,111,90,0.10)] text-[#4F6F5A] font-semibold"
                  : "border-[#E5E1D8] bg-[#FFFFFF] text-[#64748B] hover:text-[#111827]"
                }`}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>{recruiterConsent ? "Evidence: Shared" : "Evidence: Restricted"}</span>
            </button>
          ) : undefined
        }
      />
      )}

      {/* 1. UNIFIED OVERVIEW — LIGHT MODE REFERENCE HERO & ANALYTICS */}
      {resolvedRoute === "overview" && !isDarkMode && (
        <div className="space-y-8">
          {/* Reference Hero Band: Giant Title + Pill CTAs | Thin Ring Gauge | Right Hairline KPIs */}
          <section className="grid grid-cols-1 lg:grid-cols-[1.25fr_auto_auto] gap-8 lg:gap-12 items-center pt-2 pb-4">
            <div className="space-y-4">
              <h1
                className="text-[clamp(44px,5.4vw,76px)] font-normal leading-[0.96] tracking-[-0.06em] uppercase text-[#181818]"
                style={{ fontFamily: "var(--type)" }}
              >
                Career
                <br />
                Overview
              </h1>
              <p className="text-[14.5px] text-[#536664] max-w-[440px]">
                Every skill backed by proof. {totalSkillsCount} skills · {verifiedSkillsCount} verified
              </p>
              <div className="flex flex-wrap items-center gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => onNavigateTab?.("profile_evidence")}
                  className="lumina-upload-pill"
                >
                  <span className="pill-orb" aria-hidden="true">↑</span>
                  <span>Upload Evidence</span>
                </button>
                <button
                  type="button"
                  onClick={() => onNavigateTab?.("placements_internships")}
                  className="lumina-liquid-pill overflow-hidden"
                >
                  <LiquidEmberCanvas />
                  <span className="relative z-10">View Ranked Matches</span>
                </button>
              </div>
            </div>

            {/* Center-Right: Thin Circular Progress Gauge */}
            <div
              className="lumina-big-gauge justify-self-center"
              style={{ ["--pct" as string]: topMatchScore > 0 ? topMatchScore : completenessPercent }}
              aria-label={`Top readiness score ${topMatchScore > 0 ? topMatchScore : completenessPercent}%`}
            >
              <div className="relative z-10 text-center">
                <div
                  className="text-[clamp(48px,4.8vw,68px)] font-normal leading-none tracking-[-0.07em] text-[#181818] tabular-nums"
                  style={{ fontFamily: "var(--type)" }}
                >
                  {topMatchScore > 0 ? topMatchScore : completenessPercent}
                  <span className="text-[0.45em] align-middle ml-0.5">%</span>
                </div>
                <div className="text-[12px] text-[#686866] leading-snug mt-2 max-w-[100px] mx-auto">
                  Top readiness score
                </div>
              </div>
            </div>

            {/* Far Right: Minimalist Stacked KPIs */}
            <div className="flex flex-row lg:flex-col gap-6 lg:gap-4 lg:min-w-[150px] flex-wrap">
              <div className="pb-3 lg:border-b lg:border-[#CDDED9]">
                <div className="text-[11.5px] text-[#686866]">Verification ratio</div>
                <div className="text-[28px] font-normal tracking-[-0.05em] text-[#181818] tabular-nums leading-tight">
                  {verifiedRatio}
                  <span className="text-[15px] ml-0.5">%</span>
                </div>
              </div>
              <div className="pb-3 lg:border-b lg:border-[#CDDED9]">
                <div className="text-[11.5px] text-[#686866]">Verified evidence</div>
                <div className="text-[28px] font-normal tracking-[-0.05em] text-[#181818] tabular-nums leading-tight">
                  {verifiedSkillsCount} <span className="text-[#686866] text-[18px]">/ {totalSkillsCount}</span>
                </div>
              </div>
              <button
                type="button"
                onClick={() => void toggleConsent()}
                className="inline-flex items-center gap-2 text-[12.5px] text-[#181818] bg-transparent border-0 p-0 cursor-pointer hover:text-[#036873]"
              >
                <span
                  className={`h-2 w-2 rounded-full ${recruiterConsent ? "bg-[#036873]" : "bg-[#9CA3AF]"}`}
                  aria-hidden="true"
                />
                <span>{recruiterConsent ? "Evidence shared" : "Evidence restricted"}</span>
              </button>
            </div>
          </section>

          {/* 5-Column Hairline KPI Strip */}
          <div className="lumina-metric-strip grid-cols-2 lg:grid-cols-5">
            <div>
              <div className="text-[12px] text-[#686866]">Profile completeness</div>
              <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                {completenessPercent}<span className="text-[22px] ml-0.5">%</span>
              </div>
              <div className="text-[11.5px] text-[#686866]">{passedCount} of 5 checkpoints</div>
            </div>
            <div>
              <div className="text-[12px] text-[#686866]">TOTAL SKILLS</div>
              <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                {totalSkillsCount}
              </div>
              <div className="text-[11.5px] text-[#686866]">From evidence</div>
            </div>
            <div>
              <div className="text-[12px] text-[#686866]">VERIFIED SKILLS</div>
              <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                {verifiedSkillsCount}
              </div>
              <div className="text-[11.5px] text-[#686866]">{verifiedRatio}% verified</div>
            </div>
            <div>
              <div className="text-[12px] text-[#686866]">High-fit matches</div>
              <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                {strongMatchesCount}
              </div>
              <div className="text-[11.5px] text-[#686866]">{discoveries.length} market opportunities</div>
            </div>
            <div>
              <div className="text-[12px] text-[#686866]">Pending actions</div>
              <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                {pendingReviewsCount}
              </div>
              <div className="text-[11.5px] text-[#686866]">Applications & queue</div>
            </div>
          </div>

          {/* 2-Column Rounded Porcelain Reference Cards */}
          <div className="grid grid-cols-1 lg:grid-cols-[1.35fr_1fr] gap-5">
            {/* Skill Coverage Horizontal Progress Bars */}
            <div className="lumina-ref-card p-6 sm:p-7 space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="text-[20px] font-normal tracking-[-0.03em] text-[#181818]">
                  Skill coverage
                </h2>
                <div className="flex items-center gap-3 text-[12px] text-[#686866]">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-[#BFE7E2]" /> Total
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-[#036873]">
                    <span className="h-2 w-2 rounded-full bg-[#036873]" /> Verified
                  </span>
                </div>
              </div>
              {skillStrengthData.length ? (
                <div className="space-y-4 pt-1">
                  {skillStrengthData.map((row) => {
                    const maxTotal = Math.max(1, ...skillStrengthData.map((d) => d.total));
                    const totalPct = Math.round((row.total / maxTotal) * 100);
                    const verPct = row.total ? Math.round((row.verified / maxTotal) * 100) : 0;
                    return (
                      <div key={row.name} className="grid grid-cols-[96px_1fr_42px] items-center gap-4 text-[13px]">
                        <span className="text-[#181818] truncate">{row.name}</span>
                        <div className="space-y-1.5">
                          <div className="h-2 w-full rounded-full bg-[#E9F3F0] overflow-hidden">
                            <div
                              className="h-full rounded-full bg-[#C9E8E3]"
                              style={{ width: `${Math.max(8, totalPct)}%` }}
                            />
                          </div>
                          <div className="h-2 w-full rounded-full bg-[#E9F3F0] overflow-hidden">
                            <div
                              className="h-full rounded-full bg-gradient-to-r from-[#2DA69A] to-[#036873]"
                              style={{ width: `${row.verified > 0 ? Math.max(10, verPct) : 0}%` }}
                            />
                          </div>
                        </div>
                        <span className="text-right text-[12px] text-[#686866] tabular-nums">
                          {row.verified}/{row.total}
                        </span>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="py-10 text-center text-[13px] text-[#686866]">
                  No skill evidence registered yet.
                </div>
              )}
            </div>

            {/* Opportunity Scores Circular Ring Gauges */}
            <div className="lumina-ref-card p-6 sm:p-7 space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="text-[20px] font-normal tracking-[-0.03em] text-[#181818]">
                  Opportunity scores
                </h2>
                <span className="text-[12px] text-[#686866]">Exact + bonus</span>
              </div>
              {allMatchesList.length ? (
                <div className="space-y-4">
                  {allMatchesList.slice(0, 4).map((m) => {
                    const pct = Math.round(m.final_score * 100);
                    return (
                      <div key={m.id} className="flex items-center gap-4">
                        <div className="lumina-mini-score" style={{ ["--pct" as string]: pct }}>
                          <span className="relative z-10 text-[20px] font-normal tracking-[-0.05em] text-[#181818] tabular-nums">
                            {pct}<span className="text-[11px]">%</span>
                          </span>
                        </div>
                        <div className="min-w-0">
                          <div className="text-[16px] font-normal text-[#181818] truncate">
                            {m.internship_title}
                          </div>
                          <div className="text-[12px] text-[#686866] mt-0.5 tabular-nums">
                            Exact {Math.round(m.deterministic_score * 100)}% · Bonus +{Math.round(m.verification_bonus * 100)}%
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="py-10 text-center text-[13px] text-[#686866]">
                  No ranked matches available yet.
                </div>
              )}
            </div>
          </div>

          {/* Unified Verified Skill Inventory & Provenance Dossier */}
          <div className="lumina-ref-card p-6 sm:p-7 space-y-4">
            <div className="flex items-center justify-between border-b border-[#CDDED9] pb-3">
              <div className="text-[12px] uppercase tracking-[0.08em] text-[#036873] font-semibold flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-[#036873]" />
                <span>VERIFIED SKILL INVENTORY ({allSkills.length})</span>
              </div>
              <button
                type="button"
                onClick={() => onNavigateTab?.("placements_internships")}
                className="text-[12.5px] text-[#036873] hover:underline bg-transparent border-0 cursor-pointer"
              >
                All matches ({allMatchesList.length}) →
              </button>
            </div>
            <div className="flex flex-wrap gap-2.5 pt-1">
              {allSkills.map((skill) => (
                <SkillBadge key={skill.id} name={skill.canonical_name} tier={skill.verification_tier} />
              ))}
            </div>
          </div>

          <UnifiedCandidateProfile token={token} refreshKey={evidenceRefresh} hideSummaryMetrics />

          <EvidenceLifecycle
            token={token}
            refreshKey={evidenceRefresh}
            onChanged={() => {
              setEvidenceRefresh((v) => v + 1);
              void loadData();
            }}
          />
        </div>
      )}

      {/* 1. UNIFIED OVERVIEW — DARK MODE (Unchanged) */}
      {resolvedRoute === "overview" && isDarkMode && (
        <div className="space-y-8">
          {/* Readiness Dossier Header Box */}
          <div className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 sm:p-8 rounded-[16px] flex flex-col md:flex-row md:items-center justify-between gap-8 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
            <div className="space-y-2 max-w-xl">
              <div className="font-mono text-xs uppercase tracking-widest text-[#B08D57] font-semibold flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-[#B08D57]" />
                VERIFIABLE CAREER READINESS
              </div>
              <h2
                className="text-3xl sm:text-4xl font-normal text-[#111827]"
                style={{ fontFamily: "var(--font-display)" }}
              >
                Every skill backed by proof.
              </h2>
              <p className="text-sm text-[#475569] leading-relaxed">
                Your portfolio holds {totalSkillsCount} total skills, with {verifiedSkillsCount} cryptographically verified through repository activity and assessments.
              </p>
              <div className="pt-3 flex flex-wrap gap-3">
                <LiquidGlassButton size="sm" onClick={() => onNavigateTab?.("profile_evidence")}>
                  Upload Evidence
                </LiquidGlassButton>
                <button
                  type="button"
                  onClick={() => onNavigateTab?.("placements_internships")}
                  className="pill-btn-outline px-5 py-2 text-xs font-medium text-[#111827] cursor-pointer"
                >
                  View Ranked Matches
                </button>
              </div>
            </div>

            <div className="border-t md:border-t-0 md:border-l border-[#E5E1D8] pt-6 md:pt-0 md:pl-8 flex flex-col items-center justify-center text-center">
              <div className="font-mono text-xs uppercase tracking-wider text-[#64748B] mb-1 font-semibold">
                TOP READINESS SCORE
              </div>
              <div
                className="text-5xl sm:text-6xl font-normal text-[#111827]"
                style={{ fontFamily: "var(--font-display)" }}
              >
                {topMatchScore > 0 ? `${topMatchScore}%` : `${completenessPercent}%`}
              </div>
              <div className="mt-2 font-mono text-[11px] text-[#64748B]">
                Verification Ratio: <span className="text-[#B08D57] font-bold">{verifiedRatio}%</span>
              </div>
            </div>
          </div>

          {/* 5 Core Metric Readouts */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <MetricReadout
              label="PROFILE COMPLETENESS"
              value={`${completenessPercent}%`}
              subtext={`${passedCount} of 5 checkpoints`}
            />
            <MetricReadout
              label="TOTAL SKILLS"
              value={totalSkillsCount}
              subtext="Extracted from evidence"
            />
            <MetricReadout
              label="VERIFIED SKILLS"
              value={verifiedSkillsCount}
              subtext={`${verifiedRatio}% verified tier`}
            />
            <MetricReadout
              label="HIGH FIT MATCHES"
              value={strongMatchesCount}
              subtext={`${discoveries.length} market opportunities`}
            />
            <MetricReadout
              label="PENDING ACTIONS"
              value={pendingReviewsCount}
              subtext="Applications & queue"
            />
          </div>

          {/* Data Visualizations */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            {/* Skill Breakdown Chart */}
            <div className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 rounded-[16px] space-y-4 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
              <div className="flex items-center justify-between border-b border-[#E5E1D8] pb-3">
                <div className="font-mono text-xs uppercase tracking-wider text-[#111827] font-semibold">
                  Skill Breakdown by Category
                </div>
                <div className="font-mono text-[11px] text-[#64748B]">Total vs Verified</div>
              </div>
              {skillStrengthData.length ? (
                <div className="h-64 w-full pt-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={skillStrengthData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: isDarkMode ? "#969696" : "#796354" }} stroke={isDarkMode ? "#202020" : "#D8C6B9"} />
                      <YAxis tick={{ fontSize: 11, fill: isDarkMode ? "#969696" : "#796354" }} stroke={isDarkMode ? "#202020" : "#D8C6B9"} allowDecimals={false} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: "10px",
                          fontSize: "12px",
                          border: isDarkMode ? "1px solid #303030" : "1px solid #D8C6B9",
                          backgroundColor: isDarkMode ? "#050505" : "#FFFFFF",
                          color: isDarkMode ? "#E8E6E3" : "#2B1A14",
                          boxShadow: isDarkMode ? "0 4px 16px rgba(0, 0, 0, 0.30)" : "0 4px 16px rgba(43, 26, 20, 0.08)",
                        }}
                      />
                      <Bar dataKey="total" name="Total Skills" fill={isDarkMode ? "#C18A66" : "#E3AD83"} opacity={isDarkMode ? 0.55 : 0.85} radius={[4, 4, 0, 0]} />
                      <Bar dataKey="verified" name="Verified" fill={isDarkMode ? "#A66B46" : "#B87333"} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="h-48 flex items-center justify-center text-xs font-mono text-[#64748B]">
                  No skill evidence registered yet.
                </div>
              )}
            </div>

            {/* Match Breakdown Chart */}
            <div className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 rounded-[16px] space-y-4 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
              <div className="flex items-center justify-between border-b border-[#E5E1D8] pb-3">
                <div className="font-mono text-xs uppercase tracking-wider text-[#111827] font-semibold">
                  Opportunity Score Decomposition
                </div>
                <div className="font-mono text-[11px] text-[#64748B]">Exact / Semantic / Bonus</div>
              </div>
              {matchChartData.length ? (
                <div className="h-64 w-full pt-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={matchChartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: isDarkMode ? "#969696" : "#796354" }} stroke={isDarkMode ? "#202020" : "#D8C6B9"} />
                      <YAxis tick={{ fontSize: 11, fill: isDarkMode ? "#969696" : "#796354" }} stroke={isDarkMode ? "#202020" : "#D8C6B9"} domain={[0, 100]} unit="%" />
                      <Tooltip
                        contentStyle={{
                          borderRadius: "10px",
                          fontSize: "12px",
                          border: isDarkMode ? "1px solid #303030" : "1px solid #D8C6B9",
                          backgroundColor: isDarkMode ? "#050505" : "#FFFFFF",
                          color: isDarkMode ? "#E8E6E3" : "#2B1A14",
                          boxShadow: isDarkMode ? "0 4px 16px rgba(0, 0, 0, 0.30)" : "0 4px 16px rgba(43, 26, 20, 0.08)",
                        }}
                      />
                      <Bar dataKey="Exact" name="Exact Match" stackId="a" fill={isDarkMode ? "#A66B46" : "#955025"} />
                      <Bar dataKey="Semantic" name="Semantic Match" stackId="a" fill={isDarkMode ? "#C18A66" : "#B87333"} />
                      <Bar dataKey="Bonus" name="Verified Bonus" stackId="a" fill={isDarkMode ? "#4ADE80" : "#754321"} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="h-48 flex items-center justify-center text-xs font-mono text-[#64748B]">
                  No active match computations available.
                </div>
              )}
            </div>
          </div>

          {/* Top Opportunities & Applications Index */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            {/* Opportunities Table */}
            <div className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 rounded-[16px] space-y-4 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
              <div className="flex items-center justify-between border-b border-[#E5E1D8] pb-3">
                <div className="font-mono text-xs uppercase tracking-wider text-[#111827] font-semibold">
                  Top Recommended Opportunities
                </div>
                <button
                  type="button"
                  onClick={() => onNavigateTab?.("placements_internships")}
                  className="font-mono text-xs text-[#B08D57] hover:text-[#111827] font-medium transition-colors cursor-pointer"
                >
                  View All ({allMatchesList.length}) →
                </button>
              </div>

              {allMatchesList.length ? (
                <div className="space-y-3">
                  {allMatchesList.slice(0, 4).map((m) => (
                    <div
                      key={m.id}
                      className="border border-[#E5E1D8] bg-[#F7F5F0] p-4 rounded-[12px] flex items-center justify-between gap-4 hover:border-[#B08D57]/60 transition-all"
                    >
                      <div className="min-w-0">
                        <div
                          className="text-base text-[#111827] font-normal truncate"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          {m.internship_title}
                        </div>
                        <div className="font-mono text-xs text-[#64748B] mt-0.5">
                          Exact: {Math.round(m.deterministic_score * 100)}% · Bonus: <span className="text-[#B08D57]">+{Math.round(m.verification_bonus * 100)}%</span>
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <div
                          className="text-2xl text-[#111827] font-normal"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          {Math.round(m.final_score * 100)}%
                        </div>
                        <div className="font-mono text-[10px] uppercase text-[#64748B]">Fit Score</div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="py-8 text-center text-xs font-mono text-[#64748B]">
                  No ranked matches available.
                </div>
              )}
            </div>

            {/* Applications Table */}
            <div className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 rounded-[16px] space-y-4 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
              <div className="flex items-center justify-between border-b border-[#E5E1D8] pb-3">
                <div className="font-mono text-xs uppercase tracking-wider text-[#111827] font-semibold">
                  Applications & Review Queue
                </div>
                <div className="font-mono text-xs text-[#64748B]">{applications.length} Records</div>
              </div>

              {applications.length ? (
                <div className="space-y-3">
                  {applications.slice(0, 4).map((app) => (
                    <div
                      key={app.id}
                      className="border border-[#E5E1D8] bg-[#F7F5F0] p-4 rounded-[12px] flex items-center justify-between gap-4"
                    >
                      <div className="min-w-0">
                        <div
                          className="text-base text-[#111827] font-normal truncate"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          {app.application_snapshot?.job?.title || "Internship Application"}
                        </div>
                        <div className="text-xs text-[#64748B] mt-0.5">
                          {app.application_snapshot?.job?.company_name || "Partner Company"}
                        </div>
                      </div>
                      <span className="font-mono text-[11px] uppercase tracking-wider border border-[#E5E1D8] bg-[#FFFFFF] px-2.5 py-1 rounded-full text-[#475569]">
                        {app.status.replace(/_/g, " ")}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="py-8 text-center text-xs font-mono text-[#64748B]">
                  No application records filed yet.
                </div>
              )}
            </div>
          </div>
          {/* Unified Verified Skill Inventory & Provenance Dossier (merged from Lumina Intel) */}
          <div className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 sm:p-8 rounded-[16px] space-y-4 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
            <div className="flex items-center justify-between border-b border-[#E5E1D8] pb-3">
              <div className="font-mono text-[11px] uppercase tracking-widest text-[#B08D57] font-semibold flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-[#B08D57]" />
                <span>VERIFIED SKILL INVENTORY ({allSkills.length})</span>
              </div>
            </div>
            <div className="flex flex-wrap gap-2.5 pt-2">
              {allSkills.map((skill) => (
                <SkillBadge key={skill.id} name={skill.canonical_name} tier={skill.verification_tier} />
              ))}
            </div>
          </div>

          <UnifiedCandidateProfile token={token} refreshKey={evidenceRefresh} hideSummaryMetrics />

          <EvidenceLifecycle
            token={token}
            refreshKey={evidenceRefresh}
            onChanged={() => {
              setEvidenceRefresh((v) => v + 1);
              void loadData();
            }}
          />
        </div>
      )}

      <Suspense fallback={<DashboardSkeleton />}>
        {/* 2. EVIDENCE & VERIFICATION ENGINE (PROFILE DROPDOWN -> EVIDENCE) */}
        {resolvedRoute === "profile_evidence" && (
          <div className="space-y-8">
            <DigiLockerVerification
              token={token}
              onEvidenceImported={() => {
                setEvidenceRefresh((v) => v + 1);
                void loadData();
              }}
            />
            <ResumeIntelligence
              token={token}
              onChanged={() => {
                setEvidenceRefresh((v) => v + 1);
                void loadData();
              }}
            />
            <EvidenceUpload
              token={token}
              onSubmitted={() => {
                setEvidenceRefresh((v) => v + 1);
                void loadData();
              }}
            />
            <LinkedInIntelligence
              token={token}
              onChanged={() => {
                setEvidenceRefresh((v) => v + 1);
                void loadData();
              }}
            />
            <GitHubVerification
              token={token}
              evidence={passport?.evidence ?? []}
              onVerified={() => void loadData()}
            />
          </div>
        )}

        {/* 3. PLACEMENTS -> INTERNSHIPS */}
        {resolvedRoute === "placements_internships" && (
          <div className="space-y-6">
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => void handleRecomputeInternshipMatches()}
                disabled={recomputingInternshipMatches}
                className="inline-flex items-center gap-2 rounded-full border border-[#E5E1D8] bg-[#FFFFFF] px-4 py-2 font-mono text-xs text-[#0f172a] font-bold hover:bg-[#F7F5F0] hover:text-[#000000] transition-colors cursor-pointer disabled:opacity-50 shadow-2xs"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${recomputingInternshipMatches ? "animate-spin" : ""}`} />
                <span>{recomputingInternshipMatches ? "Recomputing..." : "Recompute Matches"}</span>
              </button>
            </div>
            <InternshipMatches
              token={token}
              onNavigateToDiscovery={() => onNavigateTab?.("placements_jobs")}
            />
          </div>
        )}

        {/* 4. PLACEMENTS -> JOB OPPORTUNITIES */}
        {resolvedRoute === "placements_jobs" && <ExternalJobs token={token} />}

        {/* 5. PLACEMENTS -> CAMPUS PLACEMENTS */}
        {resolvedRoute === "placements_campus" && <PlacementDrives token={token} />}

        {/* 6. EVENTS -> TEAM FORMATION */}
        {resolvedRoute === "events_team_formation" && (
          <TeamSuggestions token={token} availableSkillIds={allSkills.map((s) => s.skill_id)} />
        )}

        {/* 7. UPSKILL -> SKILL GAPS & GOALS */}
        {resolvedRoute === "upskill_gaps" && (
          <SkillGapAnalyzer
            token={token}
            onNavigateToLearning={() => onNavigateTab?.("upskill_learning")}
            onNavigateToAssessment={() => onNavigateTab?.("upskill_assessment")}
          />
        )}

        {/* 8. UPSKILL -> SKILL ASSESSMENT */}
        {resolvedRoute === "upskill_assessment" && (
          <SkillAssessments
            token={token}
            defaultMode={activeTab === "project_assessments" ? "projects" : undefined}
            onAssessmentCompleted={() => {
              void loadData();
            }}
          />
        )}

        {/* 9. UPSKILL -> LEARNING HUB */}
        {resolvedRoute === "upskill_learning" && (
          <LearningHub
            token={token}
            onCourseCompleted={() => {
              void loadData();
            }}
          />
        )}

        {/* 10. EVENTS -> MENTORSHIP */}
        {resolvedRoute === "events_mentorship" && (
          <CollaborationHub token={token} section="mentorship" />
        )}

        {/* 11. EVENTS -> HACKATHONS */}
        {resolvedRoute === "events_hackathons" && (
          <CollaborationHub token={token} section="challenges" />
        )}

        {/* 11b. SOCIAL NETWORKING MODULE */}
        {(resolvedRoute === "social_feed" ||
          resolvedRoute === "social_network" ||
          resolvedRoute === "social_messages") && (
          <SocialWorkspace
            section={
              resolvedRoute === "social_feed"
                ? "feed"
                : resolvedRoute === "social_network"
                ? "network"
                : "messages"
            }
            token={token}
            currentUserId={studentId || resolvedStudentId}
            onNavigateRoute={(route) => onNavigateTab?.(route)}
          />
        )}

        {/* 12. PROFILE -> SETTINGS */}
        {resolvedRoute === "profile_settings" && (
          <section className="border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-8 rounded-[12px] max-w-2xl space-y-4">
            <div>
              <h2
                className="text-xl font-normal text-[var(--text-primary)]"
                style={{ fontFamily: "var(--font-display)" }}
              >
                Language
              </h2>
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Choose your preferred interface language across the student portal.
              </p>
            </div>
            <div className="pt-1">
              <LanguageSelector />
            </div>
          </section>
        )}
      </Suspense>
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-8 animate-pulse font-mono text-xs text-[#64748B]">
      <div className="h-20 w-1/2 border border-[#E5E1D8] bg-[#FFFFFF] rounded-[16px]" />
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {[...Array(5)].map((_, i) => (
          <div key={i} className="h-24 border border-[#E5E1D8] bg-[#FFFFFF] rounded-[16px]" />
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="h-72 border border-[#E5E1D8] bg-[#FFFFFF] rounded-[16px]" />
        <div className="h-72 border border-[#E5E1D8] bg-[#FFFFFF] rounded-[16px]" />
      </div>
    </div>
  );
}
