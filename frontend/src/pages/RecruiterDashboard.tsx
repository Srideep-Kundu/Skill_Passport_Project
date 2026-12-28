import { useCallback, useEffect, useState, lazy, Suspense } from "react";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";
import {
  Briefcase,
  Users,
  PlusCircle,
  Search,
  Edit3,
  Trash2,
  GitBranch,
  Target,
  TrendingUp,
  Layers,
  ArrowUpRight,
} from "lucide-react";
import { ApiError, api } from "../api";
import type { CandidateMatch, Internship, InternshipRequirementInput, MatchExplanation, Skill } from "../api";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncState";
import { TypewriterText } from "../components/TypewriterText";
import { TypewriterReveal } from "../components/TypewriterReveal";
import { diagonalPageVariants, reducedMotionVariants, pageAssemblyItemVariants } from "../theme/motion";
import {
  getRecruiterRouteMeta,
  resolveRecruiterRoute,
  type RecruiterTab,
} from "../navigation/recruiterNavigation";
import { useTheme } from "../theme/ThemeContext";
import { EditorialCard, EditorialButton, LiquidGlassButton } from "../components/ui/EditorialPrimitives";
import { LiquidEmberCanvas } from "../components/ui/LiquidEmberCanvas";

const MatchExplanationPanel = lazy(async () => ({
  default: (await import("../components/MatchExplanationPanel")).MatchExplanationPanel,
}));
const RecruiterEvidenceGraph = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterEvidenceGraph")).RecruiterEvidenceGraph,
}));
const RecruiterExplainableMatches = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterExplainableMatches")).RecruiterExplainableMatches,
}));
const RecruiterCandidateComparison = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterCandidateComparison")).RecruiterCandidateComparison,
}));
const RecruiterSkillIntelligence = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterSkillIntelligence")).RecruiterSkillIntelligence,
}));
const RecruiterTalentPipeline = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterTalentPipeline")).RecruiterTalentPipeline,
}));
const RecruiterTalentDiscovery = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterTalentDiscovery")).RecruiterTalentDiscovery,
}));
const RecruiterApplications = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterApplications")).RecruiterApplications,
}));
const RecruiterAnalytics = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterAnalytics")).RecruiterAnalytics,
}));
const RecruiterProjectAssessments = lazy(async () => ({
  default: (await import("../components/recruiter/RecruiterProjectAssessments")).RecruiterProjectAssessments,
}));

function TabLoadingFallback() {
  return (
    <div className="p-8 space-y-4 rounded-xl border border-[#E5E1D8] bg-[#FFFFFF] animate-pulse">
      <div className="h-6 w-1/3 bg-[#E5E1D8] rounded" />
      <div className="h-4 w-1/2 bg-[#F7F5F0] rounded" />
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-4">
        <div className="h-28 bg-[#F7F5F0] rounded-lg" />
        <div className="h-28 bg-[#F7F5F0] rounded-lg" />
        <div className="h-28 bg-[#F7F5F0] rounded-lg" />
      </div>
    </div>
  );
}

const recruiterHeaderMap: Partial<Record<RecruiterTab, { title: string; subtitle: string }>> = {
  overview: {
    title: "Evidence-Based Talent Intelligence Platform",
    subtitle: "Real-time candidate discovery, verified skill provenance, and deterministic matching without demographic bias.",
  },
  project_assessments: {
    title: "Automated GitHub Project Assessment & Ranking",
    subtitle: "Submit candidate GitHub repositories for automated code analysis, multi-dimensional scoring, and candidate shortlisting.",
  },
  evidence_graph: {
    title: "Candidate Evidence Graph & Provenance",
    subtitle: "Inspect multi-source verification trails linking code commits, assessments, and university credentials.",
  },
  discovery: {
    title: "Talent Discovery & Verification Market",
    subtitle: "Filter pre-audited student candidates across partner universities with verified skill thresholds.",
  },
  matches: {
    title: "Explainable Algorithmic Matches",
    subtitle: "Deconstruct match scores into deterministic overlap, semantic embeddings, and verifiable proof bonuses.",
  },
  candidates: {
    title: "Explainable Algorithmic Matches",
    subtitle: "Deconstruct match scores into deterministic overlap, semantic embeddings, and verifiable proof bonuses.",
  },
  comparison: {
    title: "Candidate Evidence Comparison",
    subtitle: "Side-by-side evaluation of candidates on evidence depth, project relevance, assessment scores, and gaps.",
  },
  skills: {
    title: "Skill Gap & High-Potential Intelligence",
    subtitle: "Identify near-ready candidates, evaluate target role gaps, and sponsor structured guided upskilling pathways.",
  },
  pipeline: {
    title: "Proactive Talent Pipeline Builder",
    subtitle: "Build continuous talent pools, track institutional cohorts, and convert candidates before graduation.",
  },
  internships: {
    title: "Internship & Opportunity Management",
    subtitle: "Define required skill taxonomies, manage active opportunity listings, and review candidate applications.",
  },
  post_job: {
    title: "Post New Internship Opportunity",
    subtitle: "Define precise skill taxonomy requirements to seed algorithmic matching pipelines.",
  },
  applications: {
    title: "Candidate Applications & Staged Pipeline",
    subtitle: "Track candidate lifecycle from initial application through technical interviews to final offer.",
  },
  analytics: {
    title: "Recruiter Analytics & Market Insights",
    subtitle: "Macro intelligence on skill demand velocity, supply-to-demand ratios, and recruitment conversion funnels.",
  },
};

interface RequirementDraft extends InternshipRequirementInput {
  name: string;
}

export function RecruiterDashboard({
  token,
  activeTab = "overview",
  onSelectTab,
}: {
  token: string;
  activeTab?: RecruiterTab;
  onSelectTab?: (tab: RecruiterTab) => void;
}) {
  const prefersReducedMotion = useReducedMotion();
  const { isDarkMode } = useTheme();
  const [internships, setInternships] = useState<Internship[] | null>(null);
  const [selected, setSelected] = useState<Internship | null>(null);
  const [matches, setMatches] = useState<CandidateMatch[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [explanation, setExplanation] = useState<MatchExplanation | null>(null);
  const [internshipPage, setInternshipPage] = useState(1);
  const [internshipTotal, setInternshipTotal] = useState(0);
  const [internshipViewMode, setInternshipViewMode] = useState<"postings" | "pipeline">("postings");

  const isLegacyPipelineView = activeTab === "pipeline";
  const resolvedRoute = resolveRecruiterRoute(activeTab);
  const routeMeta = getRecruiterRouteMeta(resolvedRoute);
  const effectiveHeader = (
    isLegacyPipelineView
      ? recruiterHeaderMap.pipeline
      : null
  ) ?? { title: routeMeta.title, subtitle: routeMeta.subtitle };

  const loadInternships = useCallback(async () => {
    try {
      setError(null);
      const response = await api.internships(token, internshipPage);
      const items = Array.isArray(response?.items) ? response.items : [];
      setInternships(items);
      setInternshipTotal(response?.total || 0);
      if (items.length > 0 && !selected) {
        setSelected(items[0]);
      }
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Internships could not be loaded.");
    }
  }, [internshipPage, token, selected]);

  useEffect(() => {
    void loadInternships();
  }, [loadInternships]);

  async function selectInternship(internship: Internship) {
    setSelected(internship);
    setMatches(null);
    setExplanation(null);
    try {
      const matchRes = await api.internshipMatches(internship.id, token);
      setMatches(Array.isArray(matchRes?.items) ? matchRes.items : []);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Candidates could not be loaded.");
    }
  }

  async function showExplanation(match: CandidateMatch) {
    try {
      setExplanation(match.explanation ?? (await api.explanation(match.id, token)));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Explanation could not be loaded.");
    }
  }

  async function editInternship(internship: Internship) {
    const title = window.prompt("Internship title", internship.title);
    if (title === null || !title.trim()) return;
    const description = window.prompt("Internship description", internship.description);
    if (description === null || !description.trim()) return;
    try {
      const updated = await api.updateInternship(internship.id, { title, description }, token);
      setSelected((current) => (current?.id === updated.id ? updated : current));
      await loadInternships();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Internship could not be updated.");
    }
  }

  async function removeInternship(internship: Internship) {
    if (!window.confirm(`Delete ${internship.title}? Candidate matches will be removed.`)) return;
    try {
      await api.deleteInternship(internship.id, token);
      if (selected?.id === internship.id) {
        setSelected(null);
        setMatches(null);
      }
      await loadInternships();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Internship could not be deleted.");
    }
  }

  if (error && !internships) return <ErrorState message={error} onRetry={() => void loadInternships()} />;
  if (!internships) return <LoadingState label="Loading Lumina Intel workstation" />;

  return (
    <div className="relative w-full min-h-[calc(100vh-8rem)] text-[#111827] font-sans">
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.div
          key={activeTab}
          variants={prefersReducedMotion ? reducedMotionVariants : diagonalPageVariants}
          initial="initial"
          animate="animate"
          exit="exit"
          style={{ transformOrigin: "50% 30vh" }}
          className="w-full relative space-y-8"
        >
          {/* Header (Dark Mode or non-Overview tabs) */}
          {(isDarkMode || resolvedRoute !== "overview" || isLegacyPipelineView) && (
          <motion.header variants={prefersReducedMotion ? undefined : pageAssemblyItemVariants} className="space-y-1">
            <div className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-widest text-[#B08D57] font-semibold">
              <Briefcase className="h-3.5 w-3.5 text-[#B08D57]" />
              <span>Lumina Intel · Recruiter Talent Intelligence</span>
            </div>
            <h1 className="text-3xl sm:text-4xl font-normal text-[#111827]" style={{ fontFamily: "var(--font-display)" }}>
              <TypewriterText
                key={`${activeTab}-rec-title`}
                text={effectiveHeader.title}
                speed={16}
                delay={0.02}
              />
            </h1>
            <p className="text-xs text-[#475569]">
              <TypewriterText
                key={`${activeTab}-rec-sub`}
                text={effectiveHeader.subtitle}
                speed={12}
                delay={0.08}
              />
            </p>
          </motion.header>
          )}

          {error && <ErrorState message={error} onRetry={() => void loadInternships()} />}

          {/* TAB 1: OVERVIEW — LIGHT MODE REFERENCE DESIGN */}
          {resolvedRoute === "overview" && !isLegacyPipelineView && !isDarkMode && (
            <div className="space-y-8">
              <section className="grid grid-cols-1 lg:grid-cols-[1.25fr_auto_auto] gap-8 lg:gap-12 items-center pt-2 pb-4">
                <div className="space-y-4">
                  <h1
                    className="text-[clamp(44px,5.2vw,74px)] font-normal leading-[0.96] tracking-[-0.06em] uppercase text-[#181818]"
                    style={{ fontFamily: "var(--type)" }}
                  >
                    Recruiter
                    <br />
                    Dashboard
                  </h1>
                  <p className="text-[14.5px] text-[#536664] max-w-[440px]">
                    Talent intelligence · Evidence-backed matching without demographic bias
                  </p>
                  <div className="flex flex-wrap items-center gap-3 pt-2">
                    <button
                      type="button"
                      onClick={() => onSelectTab?.("insights_talent_discovery")}
                      className="lumina-liquid-pill overflow-hidden"
                    >
                      <LiquidEmberCanvas />
                      <span className="relative z-10 inline-flex items-center gap-2">
                        <Search className="h-4 w-4" aria-hidden="true" />
                        <span>Discover talent</span>
                      </span>
                    </button>
                    <button
                      type="button"
                      onClick={() => onSelectTab?.("talent_internship_management")}
                      className="lumina-liquid-pill overflow-hidden"
                    >
                      <LiquidEmberCanvas />
                      <span className="relative z-10 inline-flex items-center gap-2">
                        <Briefcase className="h-4 w-4" aria-hidden="true" />
                        <span>Manage internships</span>
                      </span>
                    </button>
                  </div>
                </div>

                <div
                  className="lumina-big-gauge justify-self-center"
                  style={{ ["--pct" as string]: 86 }}
                  aria-label="Average skill match 86%"
                >
                  <div className="relative z-10 text-center">
                    <div
                      className="text-[clamp(48px,4.8vw,68px)] font-normal leading-none tracking-[-0.07em] text-[#181818] tabular-nums"
                      style={{ fontFamily: "var(--type)" }}
                    >
                      86<span className="text-[0.45em] align-middle ml-0.5">%</span>
                    </div>
                    <div className="text-[12px] text-[#686866] leading-snug mt-2 max-w-[100px] mx-auto">
                      Average skill match
                    </div>
                  </div>
                </div>

                <div className="flex flex-row lg:flex-col gap-6 lg:gap-4 lg:min-w-[140px]">
                  <div className="pb-3 lg:border-b lg:border-[#CDDED9]">
                    <div className="text-[11.5px] text-[#686866]">Audited profiles</div>
                    <div className="text-[28px] font-normal tracking-[-0.05em] text-[#181818] tabular-nums leading-tight">
                      1,280
                    </div>
                  </div>
                  <div>
                    <div className="text-[11.5px] text-[#686866]">Internship-ready</div>
                    <div className="text-[28px] font-normal tracking-[-0.05em] text-[#181818] tabular-nums leading-tight">
                      42
                    </div>
                  </div>
                </div>
              </section>

              <div className="lumina-metric-strip grid-cols-2 lg:grid-cols-4">
                <div>
                  <div className="text-[12px] text-[#686866]">Candidates Analyzed</div>
                  <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                    1,280
                  </div>
                  <div className="text-[11.5px] text-[#686866]">Audited profiles</div>
                </div>
                <div>
                  <div className="text-[12px] text-[#686866]">Evidence Verified</div>
                  <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                    340
                  </div>
                  <div className="text-[11.5px] text-[#686866]">Commits &amp; certificates</div>
                </div>
                <div>
                  <div className="text-[12px] text-[#686866]">Average Skill Match</div>
                  <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                    86<span className="text-[22px] ml-0.5">%</span>
                  </div>
                  <div className="text-[11.5px] text-[#686866]">Deterministic fit score</div>
                </div>
                <div>
                  <div className="text-[12px] text-[#686866]">Internship-Ready</div>
                  <div className="text-[42px] font-normal tracking-[-0.06em] text-[#181818] tabular-nums leading-[1.08] my-2">
                    42
                  </div>
                  <div className="text-[11.5px] text-[#686866]">Ready for review</div>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-[1.1fr_1fr] gap-5">
                <div className="lumina-ref-card p-6 sm:p-7 space-y-5">
                  <div className="flex items-center justify-between">
                    <h2 className="text-[20px] font-normal tracking-[-0.03em] text-[#181818]">
                      Recent candidate matches
                    </h2>
                    <button
                      type="button"
                      onClick={() => onSelectTab?.("insights_explainable_matching")}
                      className="rounded-full bg-[#E1EEEA] hover:bg-[#D7E9E4] px-4 py-1.5 text-[12px] text-[#181818] border-0 cursor-pointer transition-colors"
                    >
                      View matches →
                    </button>
                  </div>
                  <div className="space-y-4">
                    {[
                      { initials: "MR", name: "Maya Rivera", sub: "Backend & Systems · Harbor Poly", pct: 92 },
                      { initials: "RS", name: "Rahul Sharma", sub: "Concurrency · IIIT Hyderabad", pct: 86 },
                      { initials: "AS", name: "Aarav Singh", sub: "AI / ML · NIT Trichy", pct: 81 },
                    ].map((cand) => (
                      <div key={cand.initials} className="flex items-center justify-between gap-4">
                        <div className="flex items-center gap-3.5 min-w-0">
                          <div className="h-10 w-10 rounded-full bg-[#E1EEEA] text-[#181818] flex items-center justify-center text-[12px] font-medium shrink-0">
                            {cand.initials}
                          </div>
                          <div className="min-w-0">
                            <div className="text-[16px] font-normal text-[#181818] truncate">{cand.name}</div>
                            <div className="text-[12px] text-[#686866] truncate">{cand.sub}</div>
                          </div>
                        </div>
                        <div className="lumina-mini-score" style={{ ["--pct" as string]: cand.pct }}>
                          <span className="relative z-10 text-[19px] font-normal tracking-[-0.05em] text-[#181818] tabular-nums">
                            {cand.pct}<span className="text-[10px]">%</span>
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="lumina-ref-card p-6 sm:p-7 space-y-5">
                  <div className="flex items-center justify-between">
                    <h2 className="text-[20px] font-normal tracking-[-0.03em] text-[#181818]">
                      Skill demand trends
                    </h2>
                    <span className="text-[12px] text-[#686866]">Supply ratio</span>
                  </div>
                  <div className="space-y-4">
                    {[
                      { name: "Python (AsyncIO / FastAPI)", ratio: "4.6×", pct: 85 },
                      { name: "PostgreSQL & pgvector", ratio: "4.5×", pct: 75 },
                      { name: "PyTorch & Transformers", ratio: "6.0×", pct: 65 },
                    ].map((skill) => (
                      <div key={skill.name} className="space-y-1.5">
                        <div className="flex items-center justify-between text-[13px] text-[#181818]">
                          <span>{skill.name}</span>
                          <span className="text-[12px] text-[#686866] tabular-nums">{skill.ratio}</span>
                        </div>
                        <div className="h-2 w-full rounded-full bg-[#E9F3F0] overflow-hidden">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-[#73D9CF] via-[#2DA69A] to-[#036873]"
                            style={{ width: `${skill.pct}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  { tab: "insights_evidence_graph" as const, icon: GitBranch, title: "Evidence graph", desc: "Audit multi-source proofs" },
                  { tab: "insights_talent_discovery" as const, icon: Search, title: "Talent discovery", desc: "Search verified student pools" },
                  { tab: "insights_explainable_matching" as const, icon: Target, title: "Candidate comparison", desc: "Understand why candidates rank" },
                  { tab: "talent_project_assessment" as const, icon: Layers, title: "Skill intelligence", desc: "Evaluate candidate repositories" },
                ].map((item) => (
                  <button
                    key={item.title}
                    type="button"
                    onClick={() => onSelectTab?.(item.tab)}
                    className="lumina-ref-card p-5 text-left hover:border-[#2DA69A] transition-colors cursor-pointer group"
                  >
                    <item.icon className="h-5 w-5 text-[#036873] mb-3 group-hover:scale-105 transition-transform" />
                    <div className="text-[16px] font-normal text-[#181818] flex items-center justify-between">
                      <span>{item.title}</span>
                      <ArrowUpRight className="h-4 w-4 text-[#686866] group-hover:text-[#036873]" />
                    </div>
                    <p className="text-[12.5px] text-[#686866] mt-1">{item.desc}</p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* TAB 1: OVERVIEW — DARK MODE (Unchanged) */}
          {resolvedRoute === "overview" && !isLegacyPipelineView && isDarkMode && (
            <div className="space-y-8">
              {/* Top KPI Metrics */}
              <div className="grid gap-4 sm:grid-cols-4">
                <EditorialCard className="p-5 space-y-1">
                  <span className="font-mono text-[10px] uppercase text-[#64748B] tracking-wider block">
                    Candidates Analyzed
                  </span>
                  <div className="text-3xl font-normal text-[#111827]" style={{ fontFamily: "var(--font-display)" }}>
                    1,280
                  </div>
                  <span className="text-[11px] text-[#166534] font-mono">100% Audited Profiles</span>
                </EditorialCard>

                <EditorialCard className="p-5 space-y-1">
                  <span className="font-mono text-[10px] uppercase text-[#64748B] tracking-wider block">
                    Evidence Verified
                  </span>
                  <div className="text-3xl font-normal text-[#111827]" style={{ fontFamily: "var(--font-display)" }}>
                    340
                  </div>
                  <span className="text-[11px] text-[#166534] font-mono">Cryptographic Commits & Certs</span>
                </EditorialCard>

                <EditorialCard className="p-5 space-y-1">
                  <span className="font-mono text-[10px] uppercase text-[#64748B] tracking-wider block">
                    Average Skill Match
                  </span>
                  <div className="text-3xl font-normal text-[#111827]" style={{ fontFamily: "var(--font-display)" }}>
                    86%
                  </div>
                  <span className="text-[11px] text-[#B08D57] font-mono">Deterministic Fit Score</span>
                </EditorialCard>

                <EditorialCard className="p-5 space-y-1">
                  <span className="font-mono text-[10px] uppercase text-[#64748B] tracking-wider block">
                    Internship-Ready
                  </span>
                  <div className="text-3xl font-normal text-[#166534]" style={{ fontFamily: "var(--font-display)" }}>
                    42
                  </div>
                  <span className="text-[11px] text-[#166534] font-mono">Immediate Onboarding</span>
                </EditorialCard>
              </div>

              {/* Quick Feature Navigation Cards */}
              <div className="grid gap-4 sm:grid-cols-4">
                <button
                  type="button"
                  onClick={() => onSelectTab && onSelectTab("insights_evidence_graph")}
                  className="p-5 rounded-2xl border border-[#E5E1D8] bg-[#FFFFFF] hover:border-[#B08D57] transition-all text-left group cursor-pointer shadow-xs"
                >
                  <GitBranch className="h-5 w-5 text-[#B08D57] mb-2 group-hover:scale-110 transition-transform" />
                  <h3 className="text-sm font-bold text-[#111827] flex items-center justify-between">
                    <span>Evidence Graph</span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#64748B] group-hover:text-[#B08D57]" />
                  </h3>
                  <p className="text-xs text-[#64748B] mt-1">Audit multi-source proofs</p>
                </button>

                <button
                  type="button"
                  onClick={() => onSelectTab && onSelectTab("insights_talent_discovery")}
                  className="p-5 rounded-2xl border border-[#E5E1D8] bg-[#FFFFFF] hover:border-[#B08D57] transition-all text-left group cursor-pointer shadow-xs"
                >
                  <Search className="h-5 w-5 text-[#B08D57] mb-2 group-hover:scale-110 transition-transform" />
                  <h3 className="text-sm font-bold text-[#111827] flex items-center justify-between">
                    <span>Talent Discovery</span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#64748B] group-hover:text-[#B08D57]" />
                  </h3>
                  <p className="text-xs text-[#64748B] mt-1">Search verified student pools</p>
                </button>

                <button
                  type="button"
                  onClick={() => onSelectTab && onSelectTab("insights_explainable_matching")}
                  className="p-5 rounded-2xl border border-[#E5E1D8] bg-[#FFFFFF] hover:border-[#B08D57] transition-all text-left group cursor-pointer shadow-xs"
                >
                  <Target className="h-5 w-5 text-[#B08D57] mb-2 group-hover:scale-110 transition-transform" />
                  <h3 className="text-sm font-bold text-[#111827] flex items-center justify-between">
                    <span>Explainable Matching</span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#64748B] group-hover:text-[#B08D57]" />
                  </h3>
                  <p className="text-xs text-[#64748B] mt-1">Understand why candidates rank</p>
                </button>

                <button
                  type="button"
                  onClick={() => onSelectTab && onSelectTab("talent_project_assessment")}
                  className="p-5 rounded-2xl border border-[#E5E1D8] bg-[#FFFFFF] hover:border-[#B08D57] transition-all text-left group cursor-pointer shadow-xs"
                >
                  <Layers className="h-5 w-5 text-[#B08D57] mb-2 group-hover:scale-110 transition-transform" />
                  <h3 className="text-sm font-bold text-[#111827] flex items-center justify-between">
                    <span>Project Assessment</span>
                    <ArrowUpRight className="h-3.5 w-3.5 text-[#64748B] group-hover:text-[#B08D57]" />
                  </h3>
                  <p className="text-xs text-[#64748B] mt-1">Evaluate candidate repositories</p>
                </button>
              </div>

              {/* Sections: Recent Candidate Matches & Skill Demand Trends */}
              <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
                {/* Recent Candidate Matches Preview */}
                <EditorialCard className="p-6 space-y-4">
                  <div className="flex items-center justify-between border-b border-[#E5E1D8] pb-3">
                    <h3
                      className="text-lg font-normal text-[#111827] flex items-center gap-2"
                      style={{ fontFamily: "var(--font-display)" }}
                    >
                      <Target className="h-4 w-4 text-[#B08D57]" />
                      <span>Recent Candidate Matches</span>
                    </h3>
                    <span className="font-mono text-xs text-[#64748B]">Top Fit Profiles</span>
                  </div>

                  <div className="space-y-3">
                    <div className="p-4 rounded-xl border border-[#E5E1D8] bg-[#F7F5F0] flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="h-9 w-9 rounded-full bg-[#111827] text-white flex items-center justify-center font-mono text-xs font-bold shrink-0">
                          MR
                        </div>
                        <div>
                          <h4 className="text-xs font-bold text-[#111827]">Maya Rivera</h4>
                          <p className="text-[11px] text-[#64748B]">Backend & Systems Intern · Harbor Poly</p>
                        </div>
                      </div>
                      <div className="font-mono text-right">
                        <strong className="text-base text-[#166534]">92%</strong>
                        <span className="text-[10px] text-[#64748B] block">Match Fit</span>
                      </div>
                    </div>

                    <div className="p-4 rounded-xl border border-[#E5E1D8] bg-[#F7F5F0] flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="h-9 w-9 rounded-full bg-[#111827] text-white flex items-center justify-center font-mono text-xs font-bold shrink-0">
                          RS
                        </div>
                        <div>
                          <h4 className="text-xs font-bold text-[#111827]">Rahul Sharma</h4>
                          <p className="text-[11px] text-[#64748B]">Backend Concurrency · IIIT Hyderabad</p>
                        </div>
                      </div>
                      <div className="font-mono text-right">
                        <strong className="text-base text-[#166534]">86%</strong>
                        <span className="text-[10px] text-[#64748B] block">Match Fit</span>
                      </div>
                    </div>

                    <div className="p-4 rounded-xl border border-[#E5E1D8] bg-[#F7F5F0] flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="h-9 w-9 rounded-full bg-[#111827] text-white flex items-center justify-center font-mono text-xs font-bold shrink-0">
                          AS
                        </div>
                        <div>
                          <h4 className="text-xs font-bold text-[#111827]">Aarav Singh</h4>
                          <p className="text-[11px] text-[#64748B]">AI / ML Neural Networks · NIT Trichy</p>
                        </div>
                      </div>
                      <div className="font-mono text-right">
                        <strong className="text-base text-[#166534]">81%</strong>
                        <span className="text-[10px] text-[#64748B] block">Match Fit</span>
                      </div>
                    </div>
                  </div>
                </EditorialCard>

                {/* Skill Demand Trends & Upcoming Hiring */}
                <EditorialCard className="p-6 space-y-4">
                  <div className="flex items-center justify-between border-b border-[#E5E1D8] pb-3">
                    <h3
                      className="text-lg font-normal text-[#111827] flex items-center gap-2"
                      style={{ fontFamily: "var(--font-display)" }}
                    >
                      <TrendingUp className="h-4 w-4 text-[#B08D57]" />
                      <span>Skill Demand Trends</span>
                    </h3>
                    <span className="font-mono text-xs text-[#166534] bg-[#DCFCE7] px-2 py-0.5 rounded-full font-bold">
                      Live Velocity
                    </span>
                  </div>

                  <div className="space-y-3">
                    <div className="space-y-1">
                      <div className="flex justify-between text-xs font-bold text-[#111827]">
                        <span>Python (AsyncIO / FastAPI)</span>
                        <span className="font-mono text-[#166534]">4.6x Supply</span>
                      </div>
                      <div className="h-2 rounded-full bg-[#F7F5F0] overflow-hidden border border-[#E5E1D8]">
                        <div className="h-full bg-[#B08D57] rounded-full w-[85%]" />
                      </div>
                    </div>

                    <div className="space-y-1">
                      <div className="flex justify-between text-xs font-bold text-[#111827]">
                        <span>PostgreSQL & pgvector</span>
                        <span className="font-mono text-[#166534]">4.5x Supply</span>
                      </div>
                      <div className="h-2 rounded-full bg-[#F7F5F0] overflow-hidden border border-[#E5E1D8]">
                        <div className="h-full bg-[#B08D57] rounded-full w-[75%]" />
                      </div>
                    </div>

                    <div className="space-y-1">
                      <div className="flex justify-between text-xs font-bold text-[#111827]">
                        <span>PyTorch & Transformers</span>
                        <span className="font-mono text-[#166534]">6.0x Supply</span>
                      </div>
                      <div className="h-2 rounded-full bg-[#F7F5F0] overflow-hidden border border-[#E5E1D8]">
                        <div className="h-full bg-[#B08D57] rounded-full w-[65%]" />
                      </div>
                    </div>
                  </div>

                  <div className="p-3.5 rounded-xl border border-[#B08D57]/30 bg-[rgba(176,141,87,0.08)] flex items-center justify-between mt-4">
                    <div className="text-xs">
                      <strong className="text-[#111827] block">Upcoming Hiring Needs</strong>
                      <span className="text-[#64748B]">3 active postings accepting applications</span>
                    </div>
                    <EditorialButton
                      onClick={() => onSelectTab && onSelectTab("talent_internship_management")}
                      variant="secondary"
                      size="sm"
                    >
                      Manage Roles
                    </EditorialButton>
                  </div>
                </EditorialCard>
              </div>
            </div>
          )}

          {/* TALENT PROGRAMS -> PROJECT ASSESSMENT */}
          {resolvedRoute === "talent_project_assessment" && (
            <Suspense fallback={<TabLoadingFallback />}>
              <RecruiterProjectAssessments token={token} />
            </Suspense>
          )}

          {/* INSIGHTS -> EVIDENCE GRAPH */}
          {resolvedRoute === "insights_evidence_graph" && (
            <Suspense fallback={<TabLoadingFallback />}>
              <div className="space-y-6">
                <RecruiterEvidenceGraph />
              </div>
            </Suspense>
          )}

          {/* INSIGHTS -> TALENT DISCOVERY */}
          {resolvedRoute === "insights_talent_discovery" && (
            <Suspense fallback={<TabLoadingFallback />}>
              <div className="space-y-6">
                <RecruiterTalentDiscovery />
              </div>
            </Suspense>
          )}

          {/* INSIGHTS -> EXPLAINABLE MATCHING */}
          {resolvedRoute === "insights_explainable_matching" && (
            <Suspense fallback={<TabLoadingFallback />}>
              <div className="space-y-6">
                <RecruiterExplainableMatches
                  internships={internships}
                  selectedInternship={selected}
                  onSelectInternship={(int) => void selectInternship(int)}
                  liveMatches={matches}
                  onViewLiveExplanation={(match) => void showExplanation(match)}
                />
              </div>
            </Suspense>
          )}

          {/* INSIGHTS -> CANDIDATE COMPARISON */}
          {resolvedRoute === "insights_candidate_comparison" && (
            <Suspense fallback={<TabLoadingFallback />}>
              <div className="space-y-6">
                <RecruiterCandidateComparison />
              </div>
            </Suspense>
          )}

          {/* INSIGHTS -> SKILL INTELLIGENCE */}
          {resolvedRoute === "insights_skill_intelligence" && (
            <Suspense fallback={<TabLoadingFallback />}>
              <div className="space-y-6">
                <RecruiterSkillIntelligence />
              </div>
            </Suspense>
          )}

          {/* LEGACY PIPELINE ALIAS */}
          {isLegacyPipelineView && (
            <Suspense fallback={<TabLoadingFallback />}>
              <RecruiterTalentPipeline />
            </Suspense>
          )}

          {/* TALENT PROGRAMS -> INTERNSHIP MANAGEMENT */}
          {resolvedRoute === "talent_internship_management" && !isLegacyPipelineView && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center gap-2 border-b border-[var(--border)] pb-3">
                <button
                  type="button"
                  onClick={() => setInternshipViewMode("postings")}
                  className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                    internshipViewMode === "postings"
                      ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                      : "border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  Opportunity Postings &amp; Matching
                </button>
                <button
                  type="button"
                  onClick={() => setInternshipViewMode("pipeline")}
                  className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                    internshipViewMode === "pipeline"
                      ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                      : "border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  Proactive Talent Pipeline
                </button>
              </div>

              {internshipViewMode === "pipeline" ? (
                <Suspense fallback={<TabLoadingFallback />}>
                  <RecruiterTalentPipeline />
                </Suspense>
              ) : (
                <>
              <div className="grid gap-6 xl:grid-cols-[.9fr_1.1fr]">
                {/* Form */}
                <InternshipForm token={token} onCreated={() => void loadInternships()} />

                {/* Internships List */}
                <TypewriterReveal
                  delay={0.12}
                  duration={0.52}
                  className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 rounded-[16px] flex flex-col text-[#111827] shadow-[0_8px_30px_rgba(17,24,39,0.04)]"
                >
                  <div className="flex items-center justify-between border-b border-[#E5E1D8] pb-4">
                    <div>
                      <h2
                        className="text-2xl font-normal text-[#111827] flex items-center gap-2"
                        style={{ fontFamily: "var(--font-display)" }}
                      >
                        <Briefcase className="h-5 w-5 text-[#B08D57]" />
                        <span>Your Posted Internships</span>
                      </h2>
                      <p className="text-xs text-[#475569] mt-0.5">
                        Select an opportunity to inspect ranked candidate pools
                      </p>
                    </div>
                    <span className="font-mono text-xs text-[#475569] border border-[#E5E1D8] bg-[#F7F5F0] px-3 py-1 rounded-full font-semibold">
                      {internships.length} listings
                    </span>
                  </div>

                  <div className="mt-4 flex-1">
                    {internships.length ? (
                      <>
                        <ul className="space-y-3">
                          {internships.map((internship) => {
                            const isSelected = selected?.id === internship.id;
                            return (
                              <li
                                key={internship.id}
                                className={`border p-4 rounded-[12px] transition-all ${
                                  isSelected
                                    ? "border-[#B08D57] bg-[rgba(176,141,87,0.08)]"
                                    : "border-[#E5E1D8] bg-[#F7F5F0] hover:border-[#B08D57]/60"
                                }`}
                              >
                                <button
                                  type="button"
                                  onClick={() => void selectInternship(internship)}
                                  className="w-full text-left cursor-pointer"
                                >
                                  <div className="flex items-start justify-between gap-2">
                                    <span
                                      className="text-lg font-normal text-[#111827]"
                                      style={{ fontFamily: "var(--font-display)" }}
                                    >
                                      {internship.title}
                                    </span>
                                    {isSelected && (
                                      <span className="font-mono text-[9px] uppercase tracking-wider text-white bg-[#0B0B0A] px-2.5 py-0.5 rounded-full font-semibold">
                                        Active View
                                      </span>
                                    )}
                                  </div>
                                  <span className="mt-1 block text-xs text-[#475569] line-clamp-2 leading-relaxed font-sans">
                                    {internship.description}
                                  </span>
                                </button>

                                <div className="mt-3 flex items-center justify-between border-t border-[#E5E1D8] pt-2.5 font-mono text-xs">
                                  <span className="text-[11px] text-[#64748B]">
                                    {internship.requirements.length} required skill
                                    {internship.requirements.length === 1 ? "" : "s"}
                                  </span>
                                  <div className="flex items-center gap-3">
                                    <button
                                      type="button"
                                      onClick={() => void editInternship(internship)}
                                      className="text-[#475569] hover:text-[#111827] transition-colors cursor-pointer flex items-center gap-1"
                                    >
                                      <Edit3 className="h-3 w-3" />
                                      <span>Edit</span>
                                    </button>
                                    <span className="text-[#E5E1D8]">·</span>
                                    <button
                                      type="button"
                                      onClick={() => void removeInternship(internship)}
                                      className="text-[#64748B] hover:text-[#B4534B] transition-colors cursor-pointer flex items-center gap-1"
                                    >
                                      <Trash2 className="h-3 w-3" />
                                      <span>Delete</span>
                                    </button>
                                  </div>
                                </div>
                              </li>
                            );
                          })}
                        </ul>

                        {internshipTotal > 20 && (
                          <div className="mt-4 flex items-center justify-between border-t border-[#E5E1D8] pt-3 font-mono text-xs">
                            <button
                              disabled={internshipPage === 1}
                              onClick={() => setInternshipPage((page) => page - 1)}
                              className="pill-btn-outline px-3.5 py-1 text-[#475569] disabled:opacity-30 cursor-pointer"
                            >
                              Previous
                            </button>
                            <span className="text-[#64748B]">Page {internshipPage}</span>
                            <button
                              disabled={internshipPage * 20 >= internshipTotal}
                              onClick={() => setInternshipPage((page) => page + 1)}
                              className="pill-btn-outline px-3.5 py-1 text-[#475569] disabled:opacity-30 cursor-pointer"
                            >
                              Next
                            </button>
                          </div>
                        )}
                      </>
                    ) : (
                      <EmptyState title="No internships yet">
                        Create your first internship posting to begin deterministic candidate matching.
                      </EmptyState>
                    )}
                  </div>
                </TypewriterReveal>
              </div>

              {/* Selected Internship Candidate Matches */}
              {selected && (
                <TypewriterReveal
                  delay={0.18}
                  duration={0.52}
                  className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 sm:p-7 rounded-[16px] space-y-4 text-[#111827] shadow-[0_8px_30px_rgba(17,24,39,0.04)]"
                >
                  <div className="flex items-baseline justify-between border-b border-[#E5E1D8] pb-4">
                    <div>
                      <h2
                        className="text-2xl font-normal text-[#111827] flex items-center gap-2"
                        style={{ fontFamily: "var(--font-display)" }}
                      >
                        <Users className="h-5 w-5 text-[#B08D57]" />
                        <span>
                          Ranked Candidates for{" "}
                          <span className="underline underline-offset-4 text-[#B08D57]">
                            {selected.title}
                          </span>
                        </span>
                      </h2>
                      <p className="text-xs text-[#475569] mt-0.5">
                        Candidates ordered purely by verifiable skill overlap, embeddings, and evidence depth.
                      </p>
                    </div>
                  </div>

                  {!matches ? (
                    <LoadingState label="Computing persisted candidate matches" />
                  ) : matches.length ? (
                    <ol className="space-y-3">
                      {matches.map((match, index) => (
                        <li
                          key={match.id}
                          className="flex flex-wrap items-center justify-between gap-4 border border-[#E5E1D8] bg-[#F7F5F0] p-5 rounded-[14px] hover:border-[#B08D57]/60 transition-all"
                        >
                          <div className="space-y-1.5">
                            <div className="flex items-center gap-2">
                              <span className="font-mono text-xs text-[#B08D57] font-bold">
                                #{index + 1}
                              </span>
                              <h3
                                className="text-lg font-normal text-[#111827]"
                                style={{ fontFamily: "var(--font-display)" }}
                              >
                                {match.candidate_label}
                              </h3>
                            </div>
                            <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                              <span className="border border-[#E5E1D8] bg-[#FFFFFF] px-2.5 py-0.5 text-[#475569] rounded-full">
                                Exact: {Math.round(match.deterministic_score * 100)}%
                              </span>
                              <span className="border border-[#E5E1D8] bg-[#FFFFFF] px-2.5 py-0.5 text-[#475569] rounded-full">
                                Semantic: {Math.round(match.semantic_score * 100)}%
                              </span>
                              <span className="badge-premium">
                                Verified Bonus: +{Math.round(match.verification_bonus * 100)}%
                              </span>
                            </div>
                          </div>

                          <div className="flex items-center gap-4">
                            <div className="text-right font-mono">
                              <strong
                                className="text-3xl font-normal text-[#111827] block leading-none"
                                style={{ fontFamily: "var(--font-display)" }}
                              >
                                {Math.round(match.final_score * 100)}%
                              </strong>
                              <span className="text-[10px] uppercase text-[#64748B] font-semibold">
                                Fit Score
                              </span>
                            </div>
                            <LiquidGlassButton onClick={() => void showExplanation(match)} size="sm">
                              View Breakdown
                            </LiquidGlassButton>
                          </div>
                        </li>
                      ))}
                    </ol>
                  ) : (
                    <EmptyState title="No candidate matches yet">
                      No candidate profiles match the current requirement criteria.
                    </EmptyState>
                  )}
                </TypewriterReveal>
              )}
                </>
              )}
            </div>
          )}

          {/* HIRING HUB -> CANDIDATE APPLICATIONS */}
          {resolvedRoute === "hiring_candidate_applications" && (
            <Suspense fallback={<TabLoadingFallback />}>
              <RecruiterApplications />
            </Suspense>
          )}

          {/* HIRING HUB -> ANALYTICS */}
          {resolvedRoute === "hiring_analytics" && (
            <Suspense fallback={<TabLoadingFallback />}>
              <RecruiterAnalytics token={token} />
            </Suspense>
          )}

          {/* Match Explanation Modal */}
          {explanation && (
            <Suspense fallback={null}>
              <MatchExplanationPanel explanation={explanation} onClose={() => setExplanation(null)} />
            </Suspense>
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

function InternshipForm({ token, onCreated }: { token: string; onCreated: () => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [skillQuery, setSkillQuery] = useState("");
  const [skills, setSkills] = useState<Skill[]>([]);
  const [requirements, setRequirements] = useState<RequirementDraft[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function searchSkills(query: string) {
    setSkillQuery(query);
    if (query.trim().length < 2) {
      setSkills([]);
      return;
    }
    try {
      setSkills(await api.searchSkills(query, token));
    } catch {
      setSkills([]);
    }
  }

  function addRequirement(skill: Skill) {
    if (!requirements.some((requirement) => requirement.skill_id === skill.id)) {
      setRequirements((current) => [
        ...current,
        { skill_id: skill.id, name: skill.canonical_name, is_required: true, weight: 1 },
      ]);
    }
    setSkillQuery("");
    setSkills([]);
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!requirements.length) {
      setError("Add at least one canonical skill requirement.");
      return;
    }
    setIsSubmitting(true);
    try {
      await api.createInternship({ title, description, requirements }, token);
      setTitle("");
      setDescription("");
      setRequirements([]);
      onCreated();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.detail : "Internship could not be created.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="border border-[#E5E1D8] bg-[#FFFFFF] p-6 sm:p-7 rounded-[16px] text-[#111827] font-sans space-y-4 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
      <div className="border-b border-[#E5E1D8] pb-4">
        <h2
          className="text-2xl font-normal text-[#111827] flex items-center gap-2"
          style={{ fontFamily: "var(--font-display)" }}
        >
          <PlusCircle className="h-5 w-5 text-[#B08D57]" />
          <span>Post New Internship</span>
        </h2>
        <p className="text-xs text-[#475569] mt-0.5">
          Define role details and canonical skill requirements
        </p>
      </div>

      <form onSubmit={submit} className="space-y-4">
        <div className="space-y-1">
          <label className="font-mono text-xs uppercase tracking-wider text-[#475569] block font-semibold">
            Role Title
          </label>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Backend Distributed Systems Intern"
            className="w-full rounded-md border border-[#E5E1D8] bg-[#F7F5F0] p-2.5 font-mono text-xs text-[#111827] placeholder:text-[#64748B] focus:border-[#B08D57] focus:outline-none"
          />
        </div>

        <div className="space-y-1">
          <label className="font-mono text-xs uppercase tracking-wider text-[#475569] block font-semibold">
            Role Description & Criteria
          </label>
          <textarea
            required
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe project responsibilities and engineering expectations..."
            className="w-full rounded-md border border-[#E5E1D8] bg-[#F7F5F0] p-2.5 font-mono text-xs text-[#111827] placeholder:text-[#64748B] focus:border-[#B08D57] focus:outline-none leading-relaxed"
          />
        </div>

        {/* Skill Search & Autocomplete */}
        <div className="space-y-1 relative">
          <label className="font-mono text-xs uppercase tracking-wider text-[#475569] block font-semibold">
            Add Required Taxonomy Skills
          </label>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#64748B]" />
            <input
              type="text"
              value={skillQuery}
              onChange={(e) => void searchSkills(e.target.value)}
              placeholder="Search taxonomy (e.g. Python, FastAPI, PostgreSQL, PyTorch)..."
              className="w-full rounded-md border border-[#E5E1D8] bg-[#F7F5F0] pl-8 pr-3 py-2 font-mono text-xs text-[#111827] placeholder:text-[#64748B] focus:border-[#B08D57] focus:outline-none"
            />
          </div>

          {skills.length > 0 && (
            <ul className="absolute z-10 w-full mt-1 max-h-48 overflow-y-auto rounded-md border border-[#E5E1D8] bg-[#FFFFFF] shadow-lg divide-y divide-[#E5E1D8]">
              {skills.map((skill) => (
                <li key={skill.id}>
                  <button
                    type="button"
                    onClick={() => addRequirement(skill)}
                    className="w-full text-left px-3 py-2 text-xs font-mono text-[#111827] hover:bg-[rgba(176,141,87,0.08)] flex items-center justify-between cursor-pointer"
                  >
                    <span>{skill.canonical_name}</span>
                    <span className="text-[10px] text-[#64748B] uppercase">{skill.category}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Selected Requirements List */}
        {requirements.length > 0 && (
          <div className="space-y-2 pt-2 border-t border-[#E5E1D8]">
            <span className="font-mono text-[11px] text-[#64748B] block">Selected Requirements ({requirements.length}):</span>
            <div className="flex flex-wrap gap-1.5">
              {requirements.map((req) => (
                <span
                  key={req.skill_id}
                  className="font-mono text-xs border border-[#B08D57]/40 bg-[rgba(176,141,87,0.08)] text-[#111827] px-2.5 py-1 rounded-md flex items-center gap-1.5"
                >
                  <span>{req.name}</span>
                  <button
                    type="button"
                    onClick={() =>
                      setRequirements(requirements.filter((r) => r.skill_id !== req.skill_id))
                    }
                    className="text-[#64748B] hover:text-[#B4534B] ml-1"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          </div>
        )}

        {error && <div className="p-3 rounded-md bg-[#FEE2E2] text-xs text-[#B4534B] font-mono">{error}</div>}

        <EditorialButton
          type="submit"
          disabled={isSubmitting}
          variant="primary"
          className="w-full justify-center"
        >
          {isSubmitting ? "Publishing Opportunity..." : "Publish Opportunity"}
        </EditorialButton>
      </form>
    </section>
  );
}
