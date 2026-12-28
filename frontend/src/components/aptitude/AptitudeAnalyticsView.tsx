import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { aptitudeApi } from "../../api/aptitudeService";
import { errorMessage } from "../../api/client";
import type { AptitudeAnalyticsData, AptitudeCategory } from "../../api/aptitudeTypes";

interface AptitudeAnalyticsViewProps {
  token: string;
  categories: AptitudeCategory[];
}

export function AptitudeAnalyticsView({ token, categories }: AptitudeAnalyticsViewProps) {
  const [data, setData] = useState<AptitudeAnalyticsData | null>(null);
  const [categoryId, setCategoryId] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [days, setDays] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await aptitudeApi.getAnalytics(
        { category_id: categoryId || undefined, difficulty: difficulty || undefined, days: days || undefined },
        token,
      );
      setData(res);
    } catch (err) {
      setError(errorMessage(err, "Could not load aptitude analytics."));
    } finally {
      setLoading(false);
    }
  }, [token, categoryId, difficulty, days]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  if (loading) return <div className="h-48 rounded-xl border border-[var(--border)] animate-pulse" />;
  if (error && !data) return <div className="text-xs text-red-400">{error}</div>;
  if (!data) return null;

  return (
    <div className="space-y-6">
      {/* Filters */}
      <div className="flex flex-wrap gap-3 text-xs">
        <select
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-[var(--text-primary)]"
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-[var(--text-primary)]"
        >
          <option value="">All Difficulties</option>
          {[1, 2, 3, 4, 5].map((d) => (
            <option key={d} value={String(d)}>Difficulty {d}</option>
          ))}
        </select>
        <select
          value={days}
          onChange={(e) => setDays(e.target.value)}
          className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-[var(--text-primary)]"
        >
          <option value="">All Time</option>
          <option value="7">Last 7 Days</option>
          <option value="30">Last 30 Days</option>
          <option value="90">Last 90 Days</option>
        </select>
      </div>

      {/* KPI Summary */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4 text-xs">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
          <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Accuracy</div>
          <div className="text-2xl font-semibold text-[var(--text-primary)]">
            {data.overall_accuracy !== null ? `${data.overall_accuracy}%` : "—"}
          </div>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
          <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Avg / Median Time</div>
          <div className="text-xl font-semibold text-[var(--text-primary)]">
            {data.avg_solving_seconds !== null ? `${data.avg_solving_seconds}s` : "—"} /{" "}
            {data.median_solving_seconds !== null ? `${data.median_solving_seconds}s` : "—"}
          </div>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
          <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Responses</div>
          <div className="text-lg font-semibold text-[var(--text-primary)]">
            {data.correct_count}C · {data.incorrect_count}W · {data.skipped_count}S
          </div>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
          <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Cohort Percentile</div>
          <div className="text-xl font-semibold text-[var(--accent)]">
            {data.percentile !== null ? `${data.percentile}th` : "Insufficient data"}
          </div>
          <div className="text-[10px] text-[var(--text-secondary)]">Cohort n={data.cohort_size}</div>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
          <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Arena Rating</div>
          <div className="text-xl font-semibold text-[var(--text-primary)]">{data.arena.rating}</div>
          <div className="text-[10px] text-[var(--text-secondary)]">
            {data.arena.is_ranked ? "Ranked" : "Unranked"}
          </div>
        </div>
      </div>

      {!data.has_sufficient_data && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/60 p-5 text-xs text-[var(--text-secondary)]">
          Insufficient data for statistical trends or cohort percentiles. Complete at least 5 graded questions to populate charts.
        </div>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">Category-Wise Accuracy (%)</h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.category_breakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="name" stroke="var(--text-secondary)" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="var(--text-secondary)" fontSize={11} />
                <Tooltip />
                <Bar dataKey="accuracy" fill="#B08D57" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">Weekly Accuracy Trend</h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.weekly_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="week" stroke="var(--text-secondary)" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="var(--text-secondary)" fontSize={11} />
                <Tooltip />
                <Line type="monotone" dataKey="accuracy" stroke="#4F6F5A" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">Speed vs Correctness</h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis type="number" dataKey="time_seconds" name="Seconds" stroke="var(--text-secondary)" fontSize={11} />
                <YAxis type="number" dataKey="difficulty" name="Difficulty" domain={[1, 5]} stroke="var(--text-secondary)" fontSize={11} />
                <Tooltip cursor={{ strokeDasharray: "3 3" }} />
                <Scatter name="Attempts" data={data.speed_vs_accuracy} fill="#B08D57" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">Mistake Pattern Analysis</h3>
          {data.mistake_breakdown.length === 0 ? (
            <p className="text-xs text-[var(--text-secondary)]">No classified mistakes yet.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {data.mistake_breakdown.map((m) => (
                <div key={m.type} className="flex justify-between rounded-lg border border-[var(--border)]/60 px-3 py-2">
                  <span className="capitalize text-[var(--text-primary)]">{m.type.replace(/_/g, " ")}</span>
                  <span className="font-mono text-[var(--accent)]">{m.count}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Topic Proficiency Heatmap */}
      {data.topic_heatmap.length > 0 && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">Topic Mastery Heatmap</h3>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2 text-xs">
            {data.topic_heatmap.map((t) => {
              const cls =
                t.accuracy >= 75
                  ? "border-emerald-500/40 bg-emerald-500/15"
                  : t.accuracy >= 45
                  ? "border-amber-500/40 bg-amber-500/15"
                  : "border-red-500/40 bg-red-500/15";
              return (
                <div key={t.topic} className={`rounded-lg border p-2.5 ${cls}`}>
                  <div className="truncate font-medium text-[var(--text-primary)]">{t.topic}</div>
                  <div className="font-mono text-[10px] text-[var(--text-secondary)]">
                    {t.accuracy}% · {t.total} Qs
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
