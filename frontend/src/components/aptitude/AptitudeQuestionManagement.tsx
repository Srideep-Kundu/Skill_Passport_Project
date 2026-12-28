import { useCallback, useEffect, useState } from "react";
import { aptitudeApi } from "../../api/aptitudeService";
import { errorMessage } from "../../api/client";
import type {
  AdminQuestionReport,
  AdminQuestionRow,
  AdminQuestionSource,
  AptitudeCompanyPattern,
} from "../../api/aptitudeTypes";

interface BankStats {
  total_questions: number;
  approved_questions: number;
  target_questions: number;
  topics_covered: number;
  total_topics: number;
  by_category: Array<{ name: string; slug: string; approved: number; target: number }>;
  by_difficulty: Array<{ difficulty: number; count: number }>;
}

export function AptitudeQuestionManagement({ token }: { token: string }) {
  const [questions, setQuestions] = useState<AdminQuestionRow[]>([]);
  const [sources, setSources] = useState<AdminQuestionSource[]>([]);
  const [reports, setReports] = useState<AdminQuestionReport[]>([]);
  const [patterns, setPatterns] = useState<AptitudeCompanyPattern[]>([]);
  const [stats, setStats] = useState<BankStats | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [csvText, setCsvText] = useState("");
  const [llmCat, setLlmCat] = useState("verbal-ability");
  const [llmTopic, setLlmTopic] = useState("grammar");
  const [llmCount, setLlmCount] = useState(3);
  const [versions, setVersions] = useState<Array<{ id: string; version: number; change_note: string; created_at: string }>>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [qRes, sRes, rRes, pRes, stRes] = await Promise.all([
        aptitudeApi.adminListQuestions({ status_filter: statusFilter || undefined }, token),
        aptitudeApi.adminListSources(token),
        aptitudeApi.adminListReports(token),
        aptitudeApi.listCompanyPatterns(token),
        aptitudeApi.adminGetStats(token),
      ]);
      setQuestions(qRes.items);
      setSources(sRes);
      setReports(rRes);
      setPatterns(pRes);
      setStats(stRes);
    } catch (err) {
      setError(errorMessage(err, "Unable to load question bank management."));
    }
  }, [token, statusFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleStatus(id: string, status: string) {
    try {
      await aptitudeApi.adminUpdateQuestion(id, { status, change_note: `Set status to ${status}` }, token);
      await loadAll();
    } catch (err) {
      setError(errorMessage(err, "Failed to update question."));
    }
  }

  async function handleViewVersions(id: string) {
    try {
      const rows = await aptitudeApi.adminGetQuestionVersions(id, token);
      setVersions(rows);
      setMessage(rows.length === 0 ? "No prior versions recorded yet." : `Loaded ${rows.length} version snapshot(s).`);
    } catch (err) {
      setError(errorMessage(err, "Could not fetch version history."));
    }
  }

  async function handleToggleSource(src: AdminQuestionSource) {
    try {
      await aptitudeApi.adminToggleSource(src.id, !src.is_enabled, token);
      await loadAll();
    } catch (err) {
      setError(errorMessage(err, "Failed to toggle source."));
    }
  }

  async function handleToggleCompany(pat: AptitudeCompanyPattern) {
    try {
      await aptitudeApi.adminUpdateCompanyPattern(
        pat.id,
        { is_verified: !pat.is_verified, is_enabled: !pat.is_verified },
        token,
      );
      await loadAll();
    } catch (err) {
      setError(errorMessage(err, "Could not update company pattern."));
    }
  }

  async function handleReplenish() {
    setMessage(null);
    try {
      const res = await aptitudeApi.adminReplenish(30, token);
      setMessage(`Replenished: ${res.created} created, ${res.duplicates} duplicates, ${res.rejected} rejected.`);
      await loadAll();
    } catch (err) {
      setError(errorMessage(err, "Replenishment failed."));
    }
  }

  async function handleGenerateLlm() {
    setMessage(null);
    setError(null);
    try {
      const res = await aptitudeApi.adminGenerateLlm(
        { category_slug: llmCat, topic_slug: llmTopic, difficulty: 3, count: llmCount },
        token,
      );
      setMessage(
        res.error_message
          ? `LLM generation notice: ${res.error_message}`
          : `LLM job ${res.status}: ${res.created_count} queued for review, ${res.duplicate_count} duplicates, ${res.rejected_count} rejected.`,
      );
      await loadAll();
    } catch (err) {
      setError(errorMessage(err, "LLM generation request failed."));
    }
  }

  async function handleCsv(commit: boolean) {
    if (!csvText.trim()) return;
    try {
      const res = await aptitudeApi.adminImportCsv(csvText, commit, token);
      setMessage(
        commit
          ? `CSV Imported: ${res.created} created, ${res.duplicates} duplicates, ${res.rejected} rejected.`
          : `CSV Preview: ${res.preview.length} rows parsed.`,
      );
      if (commit) {
        setCsvText("");
        await loadAll();
      }
    } catch (err) {
      setError(errorMessage(err, "CSV import failed."));
    }
  }

  return (
    <div data-testid="faculty-aptitude-management" className="space-y-6 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-[var(--text-primary)]">Aptitude Question Bank Management</h3>
          <p className="text-[var(--text-secondary)]">
            Manage approvals, versioning, bulk imports, external source toggles, LLM generation, reports, and company patterns.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleReplenish()}
          className="rounded-lg bg-[var(--accent)] px-4 py-2 font-semibold text-white cursor-pointer"
        >
          Run Replenishment Batch
        </button>
      </div>

      {error && <div className="text-red-400">{error}</div>}
      {message && <div className="text-emerald-400">{message}</div>}

      {/* Question Bank Coverage Stats */}
      {stats && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4 space-y-3">
          <div className="flex flex-wrap justify-between gap-2">
            <h4 className="font-semibold text-[var(--text-primary)]">
              Coverage: {stats.approved_questions} / {stats.target_questions} approved · {stats.topics_covered} / {stats.total_topics} topics
            </h4>
            <div className="font-mono text-[10px] text-[var(--text-secondary)]">
              Difficulties: {stats.by_difficulty.map((d) => `D${d.difficulty}:${d.count}`).join(" · ")}
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-5 gap-2">
            {stats.by_category.map((c) => (
              <div key={c.slug} className="rounded border border-[var(--border)]/60 p-2">
                <div className="truncate font-medium text-[var(--text-primary)]">{c.name}</div>
                <div className="font-mono text-[10px] text-[var(--accent)]">
                  {c.approved} / {c.target}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Sources & Licensing */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4 space-y-2">
        <h4 className="font-semibold text-[var(--text-primary)]">Question Sources & Licensing</h4>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
          {sources.map((s) => (
            <div key={s.id} className="rounded border border-[var(--border)]/60 p-2.5 space-y-1 flex flex-col justify-between">
              <div>
                <div className="font-medium text-[var(--text-primary)]">{s.name}</div>
                <div className="text-[10px] text-[var(--text-secondary)]">{s.license_name} · Target {s.target_weight_pct}%</div>
              </div>
              <button
                type="button"
                onClick={() => void handleToggleSource(s)}
                className={`self-start rounded border px-2 py-0.5 font-mono text-[10px] cursor-pointer ${
                  s.is_enabled ? "border-emerald-500/40 text-emerald-400" : "border-[var(--border)] text-[var(--text-secondary)]"
                }`}
              >
                {s.is_enabled ? "Enabled (Disable)" : "Disabled (Enable)"}
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* LLM Question Generation */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4 space-y-2">
        <h4 className="font-semibold text-[var(--text-primary)]">LLM Question Generation (Routes to Pending Review)</h4>
        <div className="flex flex-wrap gap-2">
          <input value={llmCat} onChange={(e) => setLlmCat(e.target.value)} className="rounded border border-[var(--border)] bg-transparent px-2.5 py-1" placeholder="category_slug" />
          <input value={llmTopic} onChange={(e) => setLlmTopic(e.target.value)} className="rounded border border-[var(--border)] bg-transparent px-2.5 py-1" placeholder="topic_slug" />
          <input type="number" min={1} max={10} value={llmCount} onChange={(e) => setLlmCount(Number(e.target.value) || 3)} className="w-20 rounded border border-[var(--border)] bg-transparent px-2.5 py-1" />
          <button type="button" onClick={() => void handleGenerateLlm()} className="rounded bg-[var(--accent)] px-3 py-1 text-white cursor-pointer">
            Generate Batch
          </button>
        </div>
      </div>

      {/* Bulk CSV Import */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4 space-y-2">
        <h4 className="font-semibold text-[var(--text-primary)]">Bulk CSV Import</h4>
        <textarea
          value={csvText}
          onChange={(e) => setCsvText(e.target.value)}
          rows={3}
          placeholder="prompt,category_slug,topic_slug,difficulty,question_type,option_a,option_b,option_c,option_d,correct_key,explanation"
          className="w-full rounded border border-[var(--border)] bg-transparent p-2 font-mono text-[11px] text-[var(--text-primary)]"
        />
        <div className="flex gap-2">
          <button type="button" onClick={() => void handleCsv(false)} className="rounded border border-[var(--border)] px-3 py-1 cursor-pointer">
            Preview CSV
          </button>
          <button type="button" onClick={() => void handleCsv(true)} className="rounded bg-[var(--accent)] px-3 py-1 text-white cursor-pointer">
            Commit Import
          </button>
        </div>
      </div>

      {/* Company Pattern Verification */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4 space-y-2">
        <h4 className="font-semibold text-[var(--text-primary)]">Company-Style Pattern Registry</h4>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {patterns.map((p) => (
            <div key={p.id} className="rounded border border-[var(--border)]/60 p-2 space-y-1">
              <div className="font-medium text-[var(--text-primary)]">{p.company_name}</div>
              <button
                type="button"
                onClick={() => void handleToggleCompany(p)}
                className="rounded border border-[var(--border)] px-2 py-0.5 font-mono text-[10px] cursor-pointer"
              >
                {p.is_verified ? "Verified ✓" : "Unverified"}
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Questions Review Table */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4 space-y-3">
        <div className="flex items-center justify-between">
          <h4 className="font-semibold text-[var(--text-primary)]">Question Queue ({questions.length})</h4>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[var(--text-primary)]"
          >
            <option value="">All Statuses</option>
            <option value="approved">Approved</option>
            <option value="pending_review">Pending Review</option>
            <option value="rejected">Rejected</option>
            <option value="archived">Archived</option>
          </select>
        </div>
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {questions.map((q) => (
            <div key={q.id} className="rounded border border-[var(--border)]/60 p-3 flex flex-wrap items-center justify-between gap-2">
              <div className="max-w-2xl">
                <div className="font-mono text-[10px] text-[var(--text-secondary)]">
                  {q.category_name} · {q.topic_name} · D{q.difficulty} · v{q.version} · {q.status} · {q.license_name}
                </div>
                <div className="text-[var(--text-primary)] mt-0.5">{q.prompt}</div>
              </div>
              <div className="flex gap-1.5">
                <button type="button" onClick={() => void handleViewVersions(q.id)} className="rounded border border-[var(--border)] px-2 py-1 text-[var(--text-secondary)] cursor-pointer">
                  History
                </button>
                {q.status !== "approved" && (
                  <button type="button" onClick={() => void handleStatus(q.id, "approved")} className="rounded border border-emerald-500/40 px-2 py-1 text-emerald-400 cursor-pointer">
                    Approve
                  </button>
                )}
                {q.status !== "rejected" && q.status !== "approved" && (
                  <button type="button" onClick={() => void handleStatus(q.id, "rejected")} className="rounded border border-red-500/40 px-2 py-1 text-red-400 cursor-pointer">
                    Reject
                  </button>
                )}
                {q.status !== "archived" && (
                  <button type="button" onClick={() => void handleStatus(q.id, "archived")} className="rounded border border-[var(--border)] px-2 py-1 text-[var(--text-secondary)] cursor-pointer">
                    Archive
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
        {versions.length > 0 && (
          <div className="rounded border border-[var(--border)]/60 p-2.5 text-[11px] font-mono">
            {versions.map((v) => (
              <div key={v.id}>v{v.version} — {v.change_note || "Edit"} ({v.created_at})</div>
            ))}
          </div>
        )}
      </div>

      {/* Reported Issues */}
      {reports.length > 0 && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4 space-y-2">
          <h4 className="font-semibold text-[var(--text-primary)]">Student Reported Issues ({reports.length})</h4>
          {reports.map((r) => (
            <div key={r.id} className="border-b border-[var(--border)]/40 py-2">
              <span className="font-mono text-[var(--accent)]">{r.reason}</span> — {r.details || "No additional details"} ({r.status})
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
