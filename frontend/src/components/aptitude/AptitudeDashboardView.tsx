import { useCallback, useEffect, useState } from "react";
import {
  ArrowRight,
  Award,
  Bookmark,
  CalendarClock,
  Flame,
  Play,
  RefreshCw,
  ShieldCheck,
  Target,
  TrendingUp,
  Trophy,
} from "lucide-react";
import { aptitudeApi } from "../../api/aptitudeService";
import { errorMessage } from "../../api/client";
import type { AptitudeDashboardData, AptitudeTabId } from "../../api/aptitudeTypes";

interface AptitudeDashboardViewProps {
  token: string;
  onSwitchTab: (tab: AptitudeTabId) => void;
  onStartDailyChallenge: () => void;
}

export function AptitudeDashboardView({
  token,
  onSwitchTab,
  onStartDailyChallenge,
}: AptitudeDashboardViewProps) {
  const [data, setData] = useState<AptitudeDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editingRoadmap, setEditingRoadmap] = useState(false);
  const [companiesInput, setCompaniesInput] = useState("");
  const [dailyMinutes, setDailyMinutes] = useState(45);
  const [savingRoadmap, setSavingRoadmap] = useState(false);

  const loadDashboard = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await aptitudeApi.getDashboard(token);
      setData(res);
      setCompaniesInput(res.roadmap.target_companies.join(", "));
      setDailyMinutes(res.roadmap.daily_study_minutes);
    } catch (err) {
      setError(errorMessage(err, "Unable to load Aptitude dashboard."));
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  async function handleSaveRoadmap() {
    if (!data) return;
    setSavingRoadmap(true);
    try {
      const companies = companiesInput
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const updated = await aptitudeApi.saveRoadmap(
        {
          target_companies: companies,
          target_roles: data.roadmap.target_roles,
          placement_date: data.roadmap.placement_date,
          daily_study_minutes: dailyMinutes,
        },
        token,
      );
      setData({ ...data, roadmap: updated });
      setEditingRoadmap(false);
    } catch (err) {
      setError(errorMessage(err, "Could not update roadmap preferences."));
    } finally {
      setSavingRoadmap(false);
    }
  }

  if (loading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 animate-pulse">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="h-28 rounded-xl border border-[var(--border)] bg-[var(--surface)]/50" />
        ))}
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-5 text-sm text-red-400 flex items-center justify-between gap-4">
        <span>{error}</span>
        <button
          type="button"
          onClick={() => void loadDashboard()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-red-500/40 px-3 py-1.5 text-xs font-mono cursor-pointer"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Retry
        </button>
      </div>
    );
  }

  if (!data) return null;

  const readiness = data.placement_readiness;

  return (
    <div className="space-y-6">
      {/* Contextual Actions */}
      <div className="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          onClick={() => onSwitchTab("practice")}
          className="inline-flex items-center gap-2 rounded-lg bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-white hover:opacity-90 transition cursor-pointer"
        >
          <Play className="h-3.5 w-3.5" /> Continue Practice
        </button>
        <button
          type="button"
          onClick={() => onSwitchTab("mock_tests")}
          className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)]/70 px-4 py-2 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent)] transition cursor-pointer"
        >
          <Target className="h-3.5 w-3.5" /> Attempt Mock Test
        </button>
        {data.daily_challenge && (
          <button
            type="button"
            onClick={onStartDailyChallenge}
            className="inline-flex items-center gap-2 rounded-lg border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-4 py-2 text-xs font-medium text-[var(--accent)] hover:bg-[var(--accent)]/15 transition cursor-pointer"
          >
            <Flame className="h-3.5 w-3.5" /> Start Daily Challenge
          </button>
        )}
        <button
          type="button"
          onClick={() => onSwitchTab("arena")}
          className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)]/70 px-4 py-2 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent)] transition cursor-pointer"
        >
          <Trophy className="h-3.5 w-3.5" /> Enter Arena
        </button>
        <button
          type="button"
          onClick={() => onSwitchTab("revision")}
          className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)]/70 px-4 py-2 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent)] transition cursor-pointer"
        >
          <Bookmark className="h-3.5 w-3.5" /> Resume Revision ({data.revision_summary.due_count})
        </button>
      </div>

      {/* Onboarding Empty State */}
      {!data.has_activity && (
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-md p-6 sm:p-8 space-y-3">
          <h3 className="text-lg font-medium text-[var(--text-primary)]" style={{ fontFamily: "var(--font-display)" }}>
            Start your Aptitude Preparation
          </h3>
          <p className="text-sm text-[var(--text-secondary)] max-w-2xl">
            No practice attempts or mock tests are recorded yet. Your proficiency, Placement Readiness Index,
            streaks, and analytics will populate strictly from real attempts as you practice across
            Quantitative Aptitude, Logical Reasoning, Verbal Ability, Data Interpretation, and Technical Aptitude.
          </p>
        </div>
      )}

      {/* Primary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-1">
          <div className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">Overall Proficiency</div>
          <div className="text-2xl font-semibold text-[var(--text-primary)]">
            {data.overall_proficiency !== null ? `${data.overall_proficiency}%` : "—"}
          </div>
          <div className="text-xs text-[var(--text-secondary)]">
            Accuracy: {data.overall_accuracy !== null ? `${data.overall_accuracy}%` : "No data yet"}
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-1">
          <div className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">Placement Readiness Index</div>
          <div className="text-2xl font-semibold text-[var(--accent)]">
            {readiness.score !== null ? `${readiness.score}/100` : "Insufficient data"}
          </div>
          <div className="text-xs text-[var(--text-secondary)] capitalize">{readiness.status.replace("_", " ")}</div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-1">
          <div className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">Questions & Tests</div>
          <div className="text-2xl font-semibold text-[var(--text-primary)]">
            {data.questions_attempted} <span className="text-xs font-normal text-[var(--text-secondary)]">Qs</span>
          </div>
          <div className="text-xs text-[var(--text-secondary)]">
            {data.tests_completed} mocks · Avg pace: {data.avg_response_seconds !== null ? `${data.avg_response_seconds}s` : "—"}
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-1">
          <div className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">Learning Streak</div>
          <div className="text-2xl font-semibold text-[var(--text-primary)] flex items-center gap-2">
            <Flame className="h-5 w-5 text-[var(--accent)]" /> {data.current_streak}d
          </div>
          <div className="text-xs text-[var(--text-secondary)]">Longest: {data.longest_streak} days</div>
        </div>
      </div>

      {/* Placement Readiness Breakdown & Daily Challenge */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-[var(--text-primary)] flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-[var(--accent)]" /> Placement Readiness Breakdown
            </h3>
            <span className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">{readiness.status}</span>
          </div>
          <p className="text-xs text-[var(--text-secondary)]">{readiness.disclaimer}</p>
          {Object.keys(readiness.factors).length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {Object.entries(readiness.factors).map(([key, info]) => (
                <div key={key} className="rounded-lg border border-[var(--border)]/70 p-3 space-y-1.5">
                  <div className="flex justify-between text-xs">
                    <span className="capitalize text-[var(--text-primary)]">{key.replace(/_/g, " ")}</span>
                    <span className="font-mono text-[var(--text-secondary)]">
                      {info.value}% (w={Math.round(info.weight * 100)}%)
                    </span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-[var(--border)] overflow-hidden">
                    <div
                      className="h-full rounded-full bg-[var(--accent)] transition-all"
                      style={{ width: `${Math.min(100, Math.max(0, info.value))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-3">
          <div className="font-mono text-[10px] uppercase tracking-wider text-[var(--accent)] flex items-center gap-1.5">
            <CalendarClock className="h-3.5 w-3.5" /> Daily Challenge
          </div>
          {data.daily_challenge ? (
            <>
              <div className="text-sm font-medium text-[var(--text-primary)]">
                {data.daily_challenge.category_name} — {data.daily_challenge.topic_name}
              </div>
              <div className="text-xs text-[var(--text-secondary)]">
                Difficulty {data.daily_challenge.difficulty}/5 · +{data.daily_challenge.bonus_xp} XP bonus
              </div>
              <button
                type="button"
                onClick={onStartDailyChallenge}
                className="w-full mt-2 inline-flex items-center justify-center gap-2 rounded-lg bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-white hover:opacity-90 cursor-pointer"
              >
                Solve Today&apos;s Challenge <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </>
          ) : (
            <p className="text-xs text-[var(--text-secondary)]">No daily challenge scheduled yet.</p>
          )}
          <div className="pt-3 border-t border-[var(--border)]/70 flex justify-between text-xs text-[var(--text-secondary)]">
            <span>Revision Due: {data.revision_summary.due_count}</span>
            <span>Bookmarks: {data.revision_summary.bookmarks_count}</span>
          </div>
        </div>
      </div>

      {/* Personalized Roadmap & Strong/Weak Topics */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">Personalized Preparation Roadmap</h3>
            <button
              type="button"
              onClick={() => setEditingRoadmap((v) => !v)}
              className="text-xs font-mono text-[var(--accent)] hover:underline cursor-pointer"
            >
              {editingRoadmap ? "Cancel" : "Customize"}
            </button>
          </div>

          {editingRoadmap ? (
            <div className="space-y-3 text-xs">
              <label className="block space-y-1">
                <span className="text-[var(--text-secondary)]">Target Companies (comma-separated)</span>
                <input
                  value={companiesInput}
                  onChange={(e) => setCompaniesInput(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2 text-[var(--text-primary)]"
                  placeholder="TCS, Infosys, Deloitte"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-[var(--text-secondary)]">Daily Study Minutes</span>
                <input
                  type="number"
                  min={15}
                  max={480}
                  value={dailyMinutes}
                  onChange={(e) => setDailyMinutes(Number(e.target.value) || 45)}
                  className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2 text-[var(--text-primary)]"
                />
              </label>
              <button
                type="button"
                disabled={savingRoadmap}
                onClick={() => void handleSaveRoadmap()}
                className="rounded-lg bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-white cursor-pointer disabled:opacity-60"
              >
                {savingRoadmap ? "Saving..." : "Save Roadmap"}
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="text-xs text-[var(--text-secondary)]">
                Daily goal: <strong className="text-[var(--text-primary)]">{data.roadmap.daily_study_minutes} min</strong>
                {data.roadmap.target_companies.length > 0 && ` · Targets: ${data.roadmap.target_companies.join(", ")}`}
              </div>
              <div className="space-y-2">
                {data.roadmap.recommended_topics.slice(0, 5).map((t) => (
                  <div key={t.topic_id} className="flex items-center justify-between rounded-lg border border-[var(--border)]/60 px-3 py-2 text-xs">
                    <div>
                      <div className="font-medium text-[var(--text-primary)]">{t.topic_name}</div>
                      <div className="text-[var(--text-secondary)]">{t.category_name}</div>
                    </div>
                    <div className="text-right font-mono">
                      <div className="text-[var(--text-primary)]">{t.proficiency !== null ? `${t.proficiency}%` : "New"}</div>
                      <div className="text-[10px] text-[var(--text-secondary)]">{t.recommended_daily_questions} Q/day</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="space-y-4">
          {/* Verified Aptitude Results */}
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-3">
            <h3 className="text-sm font-semibold text-[var(--text-primary)] flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[var(--accent)]" /> Verified Assessment Results
            </h3>
            {data.verified_results.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">
                No verified proctored aptitude assessments completed yet. Verified scores attach automatically to your Skill Passport.
              </p>
            ) : (
              <div className="space-y-2">
                {data.verified_results.map((r) => (
                  <div key={r.session_id} className="flex items-center justify-between rounded-lg border border-[var(--border)]/60 px-3 py-2 text-xs">
                    <div className="flex items-center gap-2">
                      <Award className="h-4 w-4 text-[var(--accent)]" />
                      <div>
                        <div className="font-medium text-[var(--text-primary)]">{r.title}</div>
                        <div className="text-[var(--text-secondary)] capitalize">
                          {r.verification_status.replace("_", " ")} · Integrity: {r.integrity_review_status.replace(/_/g, " ")}
                        </div>
                      </div>
                    </div>
                    <span className="font-mono font-semibold text-[var(--text-primary)]">{r.percentage}%</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Upcoming Tests */}
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-3">
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">Available Mock Assessments</h3>
            {data.upcoming_tests.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">No scheduled tests available.</p>
            ) : (
              <div className="space-y-2">
                {data.upcoming_tests.map((t) => (
                  <div key={t.id} className="flex items-center justify-between rounded-lg border border-[var(--border)]/60 px-3 py-2 text-xs">
                    <div>
                      <div className="font-medium text-[var(--text-primary)]">{t.title}</div>
                      <div className="text-[var(--text-secondary)]">{t.total_questions} Qs · {t.duration_minutes} min</div>
                    </div>
                    <button
                      type="button"
                      onClick={() => onSwitchTab("mock_tests")}
                      className="font-mono text-[var(--accent)] hover:underline cursor-pointer"
                    >
                      Open
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Performance */}
      {data.recent_sessions.length > 0 && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-sm p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">Recent Sessions</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[var(--border)] text-[var(--text-secondary)] font-mono">
                  <th className="py-2 pr-4">Session</th>
                  <th className="py-2 pr-4">Mode</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Score</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_sessions.map((s) => (
                  <tr key={s.id} className="border-b border-[var(--border)]/40">
                    <td className="py-2 pr-4 text-[var(--text-primary)]">{s.title}</td>
                    <td className="py-2 pr-4 capitalize text-[var(--text-secondary)]">{s.mode.replace("_", " ")}</td>
                    <td className="py-2 pr-4 capitalize text-[var(--text-secondary)]">{s.status.replace("_", " ")}</td>
                    <td className="py-2 pr-4 font-mono text-[var(--text-primary)]">{s.percentage}% ({s.raw_score}/{s.max_score})</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
