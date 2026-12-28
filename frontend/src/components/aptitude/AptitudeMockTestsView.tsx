import { useCallback, useEffect, useRef, useState } from "react";
import { Building2, CheckCircle2, Clock, Flag, Lock, ShieldCheck, XCircle } from "lucide-react";
import { aptitudeApi } from "../../api/aptitudeService";
import { errorMessage } from "../../api/client";
import type {
  AptitudeCategory,
  AptitudeCompanyPattern,
  AptitudeSession,
  AptitudeTestConfig,
} from "../../api/aptitudeTypes";
import { AptitudeChartRenderer } from "./AptitudeChartRenderer";

function getNowMs(): number {
  return Date.now();
}

interface AptitudeMockTestsViewProps {
  token: string;
  categories: AptitudeCategory[];
}

export function AptitudeMockTestsView({ token, categories }: AptitudeMockTestsViewProps) {
  const [configs, setConfigs] = useState<AptitudeTestConfig[]>([]);
  const [patterns, setPatterns] = useState<AptitudeCompanyPattern[]>([]);
  const [activeSession, setActiveSession] = useState<AptitudeSession | null>(null);
  const [idx, setIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, Record<string, unknown>>>({});
  const [flagged, setFlagged] = useState<Record<string, boolean>>({});
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const [customCount, setCustomCount] = useState(15);
  const [customDuration, setCustomDuration] = useState(20);
  const [customNeg, setCustomNeg] = useState(0.25);
  const [customCatId, setCustomCatId] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const qStartRef = useRef<number>(0);
  const autoSubmittedRef = useRef(false);

  const loadLobby = useCallback(async () => {
    try {
      setLoading(true);
      const [cRes, pRes] = await Promise.all([
        aptitudeApi.listTestConfigs(token),
        aptitudeApi.listCompanyPatterns(token),
      ]);
      setConfigs(cRes);
      setPatterns(pRes);
    } catch (err) {
      setError(errorMessage(err, "Unable to load mock test configurations."));
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadLobby();
  }, [loadLobby]);

  const handleSubmitSession = useCallback(async () => {
    if (!activeSession || submitting) return;
    setSubmitting(true);
    try {
      const done = await aptitudeApi.submitSession(
        activeSession.id,
        { idempotency_key: `submit-${activeSession.id}` },
        token,
      );
      setActiveSession(done);
    } catch (err) {
      setError(errorMessage(err, "Failed to submit test."));
    } finally {
      setSubmitting(false);
    }
  }, [activeSession, submitting, token]);

  // Server-authoritative countdown timer
  useEffect(() => {
    if (!activeSession || activeSession.status !== "in_progress" || !activeSession.expires_at) {
      setSecondsLeft(null);
      return;
    }
    const targetMs = new Date(activeSession.expires_at).getTime();
    const tick = () => {
      const rem = Math.max(0, Math.floor((targetMs - Date.now()) / 1000));
      setSecondsLeft(rem);
      if (rem === 0 && !autoSubmittedRef.current) {
        autoSubmittedRef.current = true;
        void handleSubmitSession();
      }
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [activeSession, handleSubmitSession]);

  async function launchConfig(cfg: AptitudeTestConfig) {
    setError(null);
    autoSubmittedRef.current = false;
    try {
      const sess = await aptitudeApi.startMockTest(
        {
          test_config_id: cfg.id,
          test_type: cfg.is_verified_assessment ? "verified" : "full_length",
        },
        token,
      );
      setActiveSession(sess);
      setIdx(0);
      setAnswers({});
      setFlagged({});
      qStartRef.current = getNowMs();
    } catch (err) {
      setError(errorMessage(err, "Could not start mock test."));
    }
  }

  async function launchCompanyPattern(pat: AptitudeCompanyPattern) {
    setError(null);
    autoSubmittedRef.current = false;
    try {
      const sess = await aptitudeApi.startMockTest(
        { company_pattern_id: pat.id, test_type: "company_style" },
        token,
      );
      setActiveSession(sess);
      setIdx(0);
      setAnswers({});
      setFlagged({});
      qStartRef.current = getNowMs();
    } catch (err) {
      setError(errorMessage(err, "Could not launch company-style mock test."));
    }
  }

  async function launchCustom() {
    setError(null);
    autoSubmittedRef.current = false;
    try {
      const sess = await aptitudeApi.startMockTest(
        {
          title: customCatId
            ? `${categories.find((c) => c.id === customCatId)?.name ?? "Sectional"} Mock Test`
            : "Custom Aptitude Mock Test",
          test_type: customCatId ? "sectional" : "custom",
          category_ids: customCatId ? [customCatId] : [],
          question_count: customCount,
          duration_minutes: customDuration,
          negative_marks: customNeg,
        },
        token,
      );
      setActiveSession(sess);
      setIdx(0);
      setAnswers({});
      setFlagged({});
      qStartRef.current = getNowMs();
    } catch (err) {
      setError(errorMessage(err, "Could not create custom mock test."));
    }
  }

  async function autosaveAnswer(questionId: string, answerPayload: Record<string, unknown>, markReview?: boolean) {
    if (!activeSession || activeSession.status !== "in_progress") return;
    setAnswers((prev) => ({ ...prev, [questionId]: answerPayload }));
    try {
      await aptitudeApi.submitAnswer(
        activeSession.id,
        {
          question_id: questionId,
          answer_payload: answerPayload,
          response_time_ms: Math.max(0, getNowMs() - qStartRef.current),
          marked_for_review: markReview ?? Boolean(flagged[questionId]),
        },
        token,
      );
    } catch (err) {
      setError(errorMessage(err, "Autosave failed — check network connection."));
    }
  }

  // Post-submit Review View
  if (activeSession && (activeSession.status === "submitted" || activeSession.status === "timed_out")) {
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)]/75 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="font-mono text-[10px] uppercase tracking-wider text-[var(--accent)]">
                {activeSession.status === "timed_out" ? "Auto-Submitted on Timeout" : "Submitted Result"}
              </div>
              <h3 className="text-xl font-medium text-[var(--text-primary)]" style={{ fontFamily: "var(--font-display)" }}>
                {activeSession.title}
              </h3>
            </div>
            <div className="text-right font-mono">
              <div className="text-3xl font-semibold text-[var(--accent)]">{activeSession.percentage}%</div>
              <div className="text-xs text-[var(--text-secondary)]">
                {activeSession.raw_score} / {activeSession.max_score} marks
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-lg border border-[var(--border)] p-3">Correct: <strong>{activeSession.correct_count}</strong></div>
            <div className="rounded-lg border border-[var(--border)] p-3">Incorrect: <strong>{activeSession.incorrect_count}</strong></div>
            <div className="rounded-lg border border-[var(--border)] p-3">Skipped: <strong>{activeSession.skipped_count}</strong></div>
            <div className="rounded-lg border border-[var(--border)] p-3 capitalize">
              Verification: <strong>{activeSession.verification_status.replace("_", " ")}</strong>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setActiveSession(null)}
            className="rounded-lg bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
          >
            Back to Mock Tests
          </button>
        </div>

        <div className="space-y-3">
          {activeSession.review_questions.map((rq, i) => (
            <div key={rq.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[var(--text-secondary)]">
                  Q{i + 1} · {rq.category_name} · {rq.topic_name}
                </span>
                {rq.is_correct === true ? (
                  <span className="inline-flex items-center gap-1 text-emerald-400"><CheckCircle2 className="h-3.5 w-3.5" /> +{rq.marks_awarded}</span>
                ) : rq.is_correct === false ? (
                  <span className="inline-flex items-center gap-1 text-red-400"><XCircle className="h-3.5 w-3.5" /> {rq.marks_awarded}</span>
                ) : (
                  <span className="text-[var(--text-secondary)]">Skipped</span>
                )}
              </div>
              <p className="text-sm text-[var(--text-primary)]">{rq.prompt}</p>
              <p className="text-[var(--text-secondary)]"><strong>Explanation:</strong> {rq.explanation}</p>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Active Timed Test Execution View (no answers/tutor exposed!)
  if (activeSession) {
    const q = activeSession.questions[idx];
    const mins = secondsLeft !== null ? Math.floor(secondsLeft / 60) : 0;
    const secs = secondsLeft !== null ? secondsLeft % 60 : 0;

    return (
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="lg:col-span-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)]/80 p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)]/70 pb-3">
            <div>
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">{activeSession.title}</h3>
              <p className="text-[11px] font-mono text-[var(--text-secondary)]">
                +{activeSession.positive_marks} / -{activeSession.negative_marks} marking · Tutor disabled during test
              </p>
            </div>
            <div className="inline-flex items-center gap-2 rounded-full border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-3 py-1 font-mono text-xs text-[var(--accent)]">
              <Clock className="h-3.5 w-3.5" /> {String(mins).padStart(2, "0")}:{String(secs).padStart(2, "0")}
            </div>
          </div>

          {error && <div className="text-xs text-red-400">{error}</div>}

          {q && (
            <>
              <div className="text-[11px] font-mono text-[var(--text-secondary)]">
                Q{idx + 1} / {activeSession.questions.length} · {q.section_name || q.category_name} · {q.topic_name}
              </div>
              <p className="text-sm sm:text-base text-[var(--text-primary)] whitespace-pre-wrap">{q.prompt}</p>
              {q.code_snippet && (
                <pre className="overflow-x-auto rounded-xl border border-[var(--border)] bg-black/25 p-4 text-xs font-mono text-[var(--text-primary)]">
                  <code>{q.code_snippet}</code>
                </pre>
              )}
              {q.chart_spec && <AptitudeChartRenderer spec={q.chart_spec} />}

              {q.question_type === "numerical" ? (
                <input
                  type="number"
                  step="any"
                  value={String(answers[q.id]?.value ?? "")}
                  onChange={(e) => {
                    const num = Number(e.target.value);
                    if (e.target.value !== "" && Number.isFinite(num)) {
                      void autosaveAnswer(q.id, { value: num });
                    }
                  }}
                  placeholder="Numerical answer (autosaved)"
                  className="w-full max-w-xs rounded-lg border border-[var(--border)] bg-transparent px-3 py-2 text-sm text-[var(--text-primary)] font-mono"
                />
              ) : (
                <div className="space-y-2">
                  {q.options.map((opt) => {
                    const selected = String(answers[q.id]?.key ?? "") === opt.option_key;
                    return (
                      <button
                        key={opt.option_key}
                        type="button"
                        onClick={() => void autosaveAnswer(q.id, { key: opt.option_key })}
                        className={`w-full text-left rounded-xl border px-4 py-3 text-sm flex items-center gap-3 cursor-pointer ${
                          selected ? "border-[var(--accent)] bg-[var(--accent)]/12" : "border-[var(--border)]"
                        }`}
                      >
                        <span className="font-mono text-xs text-[var(--accent)] font-semibold">{opt.option_key}</span>
                        <span className="text-[var(--text-primary)]">{opt.label}</span>
                      </button>
                    );
                  })}
                </div>
              )}

              <div className="flex flex-wrap justify-between gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => {
                    const nextFlag = !flagged[q.id];
                    setFlagged((p) => ({ ...p, [q.id]: nextFlag }));
                    if (answers[q.id]) void autosaveAnswer(q.id, answers[q.id], nextFlag);
                  }}
                  className={`inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 text-xs cursor-pointer ${
                    flagged[q.id] ? "border-amber-500 text-amber-400" : "border-[var(--border)] text-[var(--text-secondary)]"
                  }`}
                >
                  <Flag className="h-3.5 w-3.5" /> {flagged[q.id] ? "Marked" : "Mark for Review"}
                </button>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={() => {
                      setIdx((n) => n - 1);
                      qStartRef.current = Date.now();
                    }}
                    className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs cursor-pointer disabled:opacity-40"
                  >
                    Previous
                  </button>
                  <button
                    type="button"
                    disabled={idx >= activeSession.questions.length - 1}
                    onClick={() => {
                      setIdx((n) => n + 1);
                      qStartRef.current = Date.now();
                    }}
                    className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs cursor-pointer disabled:opacity-40"
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Question Palette */}
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)]/75 p-5 space-y-4 h-fit">
          <div className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">Question Navigator</div>
          <div className="grid grid-cols-5 gap-2">
            {activeSession.questions.map((item, i) => {
              const isAns = Boolean(answers[item.id]);
              const isFlag = Boolean(flagged[item.id]);
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setIdx(i);
                    qStartRef.current = Date.now();
                  }}
                  className={`h-8 rounded text-xs font-mono border cursor-pointer ${
                    i === idx
                      ? "border-[var(--accent)] ring-1 ring-[var(--accent)]"
                      : isFlag
                      ? "border-amber-500/70 bg-amber-500/15"
                      : isAns
                      ? "border-emerald-500/60 bg-emerald-500/15"
                      : "border-[var(--border)]"
                  }`}
                >
                  {i + 1}
                </button>
              );
            })}
          </div>
          <button
            type="button"
            disabled={submitting}
            onClick={() => void handleSubmitSession()}
            className="w-full rounded-lg bg-[var(--accent)] px-4 py-2.5 text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
          >
            {submitting ? "Submitting..." : "Submit Test"}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-400">
          {error}
        </div>
      )}

      {/* Standard & Verified Assessments */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold text-[var(--text-primary)]">Placement & Verified Mock Tests</h3>
        {loading ? (
          <div className="h-24 rounded-xl border border-[var(--border)] animate-pulse" />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {configs.map((cfg) => (
              <div key={cfg.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3 flex flex-col justify-between">
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2 text-[10px] font-mono uppercase tracking-wider text-[var(--accent)]">
                    {cfg.is_verified_assessment ? (
                      <><ShieldCheck className="h-3.5 w-3.5" /> Verified Proctored Assessment</>
                    ) : (
                      "Full-Length Mock Test"
                    )}
                  </div>
                  <h4 className="text-base font-medium text-[var(--text-primary)]">{cfg.title}</h4>
                  <p className="text-xs text-[var(--text-secondary)]">{cfg.description}</p>
                  <div className="text-[11px] font-mono text-[var(--text-secondary)]">
                    {cfg.total_questions} Qs · {cfg.duration_minutes} min · +{cfg.positive_marks} / -{cfg.negative_marks}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void launchConfig(cfg)}
                  className="self-start rounded-lg bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
                >
                  Start Assessment
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Custom Mock Test Builder */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-4">
        <h3 className="text-sm font-semibold text-[var(--text-primary)]">Custom / Sectional Mock Builder</h3>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
          <select
            value={customCatId}
            onChange={(e) => setCustomCatId(e.target.value)}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)]"
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
          <input
            type="number"
            min={5}
            max={60}
            value={customCount}
            onChange={(e) => setCustomCount(Math.max(5, Math.min(60, Number(e.target.value) || 15)))}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)]"
            aria-label="Question count"
          />
          <input
            type="number"
            min={5}
            max={180}
            value={customDuration}
            onChange={(e) => setCustomDuration(Math.max(5, Math.min(180, Number(e.target.value) || 20)))}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)]"
            aria-label="Duration minutes"
          />
          <input
            type="number"
            step="0.25"
            min={0}
            max={2}
            value={customNeg}
            onChange={(e) => setCustomNeg(Math.max(0, Number(e.target.value) || 0))}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)]"
            aria-label="Negative marks"
          />
        </div>
        <button
          type="button"
          onClick={() => void launchCustom()}
          className="rounded-lg border border-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent)] hover:bg-[var(--accent)]/10 cursor-pointer"
        >
          Launch Custom Mock Test
        </button>
      </div>

      {/* Company-Style Pattern Registry */}
      <div className="space-y-3">
        <div>
          <h3 className="text-sm font-semibold text-[var(--text-primary)] flex items-center gap-2">
            <Building2 className="h-4 w-4 text-[var(--accent)]" /> Company-Style Mock Test Registry
          </h3>
          <p className="text-xs text-[var(--text-secondary)]">
            Only patterns verified against published sources are enabled. Generated sets are company-style mocks, not official past papers.
          </p>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          {patterns.map((p) => (
            <div key={p.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/60 p-4 space-y-2 text-xs">
              <div className="font-semibold text-[var(--text-primary)]">{p.company_name}</div>
              <div className="text-[10px] font-mono text-[var(--text-secondary)]">
                {p.is_verified && p.is_enabled ? "Verified Pattern" : "Pending Verification"}
              </div>
              {p.is_verified && p.is_enabled ? (
                <button
                  type="button"
                  onClick={() => void launchCompanyPattern(p)}
                  className="w-full rounded bg-[var(--accent)] px-2.5 py-1.5 text-[11px] font-medium text-white cursor-pointer"
                >
                  Start Mock
                </button>
              ) : (
                <div className="inline-flex items-center gap-1 text-[10px] text-[var(--text-secondary)]">
                  <Lock className="h-3 w-3" /> Disabled
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
