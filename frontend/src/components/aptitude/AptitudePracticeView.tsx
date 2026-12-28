import { useCallback, useEffect, useRef, useState } from "react";
import {
  Bookmark,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Flag,
  HelpCircle,
  Lightbulb,
  SkipForward,
  Sparkles,
  XCircle,
} from "lucide-react";
import { aptitudeApi } from "../../api/aptitudeService";
import { errorMessage } from "../../api/client";
import type {
  AptitudeAnswerFeedback,
  AptitudeCategory,
  AptitudeQuestionSafe,
  AptitudeSession,
} from "../../api/aptitudeTypes";
import { AptitudeChartRenderer } from "./AptitudeChartRenderer";

interface AptitudePracticeViewProps {
  token: string;
  categories: AptitudeCategory[];
  initialSession?: AptitudeSession | null;
  onClearInitialSession?: () => void;
}

const DIFFICULTY_OPTIONS = [
  { value: "", label: "All Difficulties" },
  { value: "1", label: "Beginner" },
  { value: "2", label: "Easy" },
  { value: "3", label: "Medium" },
  { value: "4", label: "Hard" },
  { value: "5", label: "Expert" },
];

export function AptitudePracticeView({
  token,
  categories,
  initialSession,
  onClearInitialSession,
}: AptitudePracticeViewProps) {
  const [categoryId, setCategoryId] = useState("");
  const [topicId, setTopicId] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [questionCount, setQuestionCount] = useState(10);
  const [isTimed, setIsTimed] = useState(false);
  const [adaptive, setAdaptive] = useState(true);
  const [filterMode, setFilterMode] = useState<"all" | "incorrect" | "unattempted">("all");

  const [session, setSession] = useState<AptitudeSession | null>(initialSession ?? null);
  const [idx, setIdx] = useState(0);
  const [selectedKey, setSelectedKey] = useState("");
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [numericalValue, setNumericalValue] = useState("");
  const [feedbackMap, setFeedbackMap] = useState<Record<string, AptitudeAnswerFeedback>>({});
  const [bookmarkedMap, setBookmarkedMap] = useState<Record<string, boolean>>({});
  const [reportOpen, setReportOpen] = useState(false);
  const [reportReason, setReportReason] = useState("incorrect_answer");
  const [reportDetails, setReportDetails] = useState("");
  const [reportStatus, setReportStatus] = useState<string | null>(null);
  const [tutorMessages, setTutorMessages] = useState<Array<{ mode: string; content: string; provider: string }>>([]);
  const [tutorLoading, setTutorLoading] = useState(false);
  const [tutorInput, setTutorInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const qStartRef = useRef<number>(0);

  useEffect(() => {
    if (initialSession) {
      setSession(initialSession);
      setIdx(0);
      setFeedbackMap({});
      qStartRef.current = Date.now();
      onClearInitialSession?.();
    }
  }, [initialSession, onClearInitialSession]);

  const currentQuestion: AptitudeQuestionSafe | null = session?.questions[idx] ?? null;

  useEffect(() => {
    qStartRef.current = Date.now();
    setSelectedKey("");
    setSelectedKeys([]);
    setNumericalValue("");
    setTutorMessages([]);
    setReportOpen(false);
    setReportStatus(null);
  }, [idx, session?.id]);

  const selectedCategory = categories.find((c) => c.id === categoryId);
  const topics = selectedCategory?.topics ?? [];

  async function handleStart() {
    setLoading(true);
    setError(null);
    try {
      const created = await aptitudeApi.startPractice(
        {
          category_id: categoryId || null,
          topic_id: topicId || null,
          difficulty: difficulty ? Number(difficulty) : null,
          question_count: questionCount,
          is_timed: isTimed,
          duration_minutes: isTimed ? questionCount : null,
          adaptive,
          filter_mode: filterMode,
        },
        token,
      );
      setSession(created);
      setIdx(0);
      setFeedbackMap({});
      const bm: Record<string, boolean> = {};
      created.questions.forEach((q) => {
        bm[q.id] = q.is_bookmarked;
      });
      setBookmarkedMap(bm);
    } catch (err) {
      setError(errorMessage(err, "Could not start practice session."));
    } finally {
      setLoading(false);
    }
  }

  const handleSubmitCurrent = useCallback(
    async (skipped = false) => {
      if (!session || !currentQuestion) return;
      let payload: Record<string, unknown> | null = null;
      if (!skipped) {
        if (currentQuestion.question_type === "mcq" || currentQuestion.question_type === "true_false") {
          if (!selectedKey) return;
          payload = { key: selectedKey };
        } else if (currentQuestion.question_type === "multi_select") {
          if (selectedKeys.length === 0) return;
          payload = { keys: selectedKeys };
        } else {
          const parsed = Number(numericalValue);
          if (!Number.isFinite(parsed)) return;
          payload = { value: parsed };
        }
      }
      const elapsed = Math.max(0, Date.now() - qStartRef.current);
      try {
        const fb = await aptitudeApi.submitAnswer(
          session.id,
          {
            question_id: currentQuestion.id,
            answer_payload: payload,
            response_time_ms: elapsed,
            skipped,
          },
          token,
        );
        setFeedbackMap((prev) => ({ ...prev, [currentQuestion.id]: fb }));
      } catch (err) {
        setError(errorMessage(err, "Failed to submit answer."));
      }
    },
    [session, currentQuestion, selectedKey, selectedKeys, numericalValue, token],
  );

  // Keyboard navigation (ArrowLeft / ArrowRight)
  useEffect(() => {
    if (!session) return;
    function onKey(e: KeyboardEvent) {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "ArrowRight" && session && idx < session.questions.length - 1) setIdx((n) => n + 1);
      if (e.key === "ArrowLeft" && idx > 0) setIdx((n) => n - 1);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [session, idx]);

  async function handleToggleBookmark() {
    if (!currentQuestion) return;
    try {
      const res = await aptitudeApi.toggleBookmark(currentQuestion.id, "", token);
      setBookmarkedMap((prev) => ({ ...prev, [currentQuestion.id]: res.bookmarked }));
    } catch (err) {
      setError(errorMessage(err, "Could not update bookmark."));
    }
  }

  async function handleReport() {
    if (!currentQuestion) return;
    try {
      await aptitudeApi.reportQuestion(currentQuestion.id, reportReason, reportDetails, token);
      setReportStatus("Reported for faculty review.");
      setReportDetails("");
      setReportOpen(false);
    } catch (err) {
      setError(errorMessage(err, "Could not submit report."));
    }
  }

  async function handleAskTutor(mode: "hint" | "step_by_step" | "alternative" | "shortcut" | "concept" | "followup") {
    if (!currentQuestion) return;
    setTutorLoading(true);
    try {
      const res = await aptitudeApi.askTutor(
        {
          question_id: currentQuestion.id,
          mode,
          message: mode === "followup" ? tutorInput : "",
        },
        token,
      );
      setTutorMessages((prev) => [...prev, { mode: res.mode, content: res.content, provider: res.provider_used }]);
      if (mode === "followup") setTutorInput("");
    } catch (err) {
      setError(errorMessage(err, "Tutor request failed."));
    } finally {
      setTutorLoading(false);
    }
  }

  async function handleFinishSession() {
    if (!session) return;
    try {
      await aptitudeApi.submitSession(session.id, {}, token);
      setSession(null);
    } catch (err) {
      setError(errorMessage(err, "Could not close session."));
    }
  }

  if (!session) {
    return (
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-md p-6 space-y-5">
        <div>
          <h3 className="text-lg font-medium text-[var(--text-primary)]" style={{ fontFamily: "var(--font-display)" }}>
            Configure Topic-Wise Practice
          </h3>
          <p className="text-xs text-[var(--text-secondary)] mt-1">
            Practice across all five categories with adaptive difficulty, immediate explanations, shortcuts, and the AI Tutor.
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-400">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
          <label className="space-y-1.5">
            <span className="font-mono uppercase tracking-wider text-[10px] text-[var(--text-secondary)]">Category</span>
            <select
              value={categoryId}
              onChange={(e) => {
                setCategoryId(e.target.value);
                setTopicId("");
              }}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)]"
            >
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.approved_count})
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1.5">
            <span className="font-mono uppercase tracking-wider text-[10px] text-[var(--text-secondary)]">Topic</span>
            <select
              value={topicId}
              onChange={(e) => setTopicId(e.target.value)}
              disabled={!categoryId}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)] disabled:opacity-50"
            >
              <option value="">All Topics</option>
              {topics.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({t.approved_count})
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1.5">
            <span className="font-mono uppercase tracking-wider text-[10px] text-[var(--text-secondary)]">Difficulty</span>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)]"
            >
              {DIFFICULTY_OPTIONS.map((d) => (
                <option key={d.value} value={d.value}>{d.label}</option>
              ))}
            </select>
          </label>

          <label className="space-y-1.5">
            <span className="font-mono uppercase tracking-wider text-[10px] text-[var(--text-secondary)]">Question Filter</span>
            <select
              value={filterMode}
              onChange={(e) => setFilterMode(e.target.value as "all" | "incorrect" | "unattempted")}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)]"
            >
              <option value="all">All Approved Questions</option>
              <option value="unattempted">Unattempted Only</option>
              <option value="incorrect">Previously Incorrect</option>
            </select>
          </label>

          <label className="space-y-1.5">
            <span className="font-mono uppercase tracking-wider text-[10px] text-[var(--text-secondary)]">Questions</span>
            <input
              type="number"
              min={1}
              max={50}
              value={questionCount}
              onChange={(e) => setQuestionCount(Math.max(1, Math.min(50, Number(e.target.value) || 10)))}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text-primary)]"
            />
          </label>

          <div className="flex flex-col justify-end gap-2">
            <label className="inline-flex items-center gap-2 text-xs text-[var(--text-primary)] cursor-pointer">
              <input type="checkbox" checked={adaptive} onChange={(e) => setAdaptive(e.target.checked)} />
              Adaptive Difficulty Engine
            </label>
            <label className="inline-flex items-center gap-2 text-xs text-[var(--text-primary)] cursor-pointer">
              <input type="checkbox" checked={isTimed} onChange={(e) => setIsTimed(e.target.checked)} />
              Timed Practice (1 min / question)
            </label>
          </div>
        </div>

        <button
          type="button"
          disabled={loading}
          onClick={() => void handleStart()}
          className="rounded-lg bg-[var(--accent)] px-5 py-2.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer disabled:opacity-60"
        >
          {loading ? "Starting..." : "Start Practice Session"}
        </button>
      </div>
    );
  }

  if (!currentQuestion) return null;
  const feedback = feedbackMap[currentQuestion.id];
  const isBookmarked = bookmarkedMap[currentQuestion.id] ?? currentQuestion.is_bookmarked;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      {/* Main Question Panel */}
      <div className="lg:col-span-2 rounded-2xl border border-[var(--border)] bg-[var(--surface)]/75 backdrop-blur-md p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)]/70 pb-3">
          <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
            <span className="rounded-full bg-[var(--accent)]/15 text-[var(--accent)] px-2.5 py-0.5">
              Q {idx + 1} / {session.questions.length}
            </span>
            <span className="text-[var(--text-secondary)]">
              {currentQuestion.category_name} · {currentQuestion.topic_name}
            </span>
            <span className="rounded border border-[var(--border)] px-2 py-0.5 text-[var(--text-secondary)]">
              {currentQuestion.difficulty_label} · ~{currentQuestion.estimated_seconds}s
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void handleToggleBookmark()}
              aria-label="Bookmark question"
              className={`rounded-lg border px-2.5 py-1 text-xs inline-flex items-center gap-1 cursor-pointer ${
                isBookmarked ? "border-[var(--accent)] text-[var(--accent)]" : "border-[var(--border)] text-[var(--text-secondary)]"
              }`}
            >
              <Bookmark className="h-3.5 w-3.5" /> {isBookmarked ? "Saved" : "Save"}
            </button>
            <button
              type="button"
              onClick={() => setReportOpen((v) => !v)}
              className="rounded-lg border border-[var(--border)] px-2.5 py-1 text-xs text-[var(--text-secondary)] inline-flex items-center gap-1 cursor-pointer"
            >
              <Flag className="h-3.5 w-3.5" /> Report
            </button>
            <button
              type="button"
              onClick={() => void handleFinishSession()}
              className="rounded-lg border border-[var(--border)] px-2.5 py-1 text-xs text-[var(--text-primary)] cursor-pointer"
            >
              Finish
            </button>
          </div>
        </div>

        {error && <div className="text-xs text-red-400">{error}</div>}
        {reportStatus && <div className="text-xs text-emerald-400">{reportStatus}</div>}

        {reportOpen && (
          <div className="rounded-xl border border-[var(--border)] p-4 space-y-2 text-xs">
            <select
              value={reportReason}
              onChange={(e) => setReportReason(e.target.value)}
              className="w-full rounded border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-[var(--text-primary)]"
            >
              <option value="incorrect_answer">Incorrect Answer</option>
              <option value="ambiguous_prompt">Ambiguous Prompt</option>
              <option value="typo_formatting">Typo / Formatting</option>
            </select>
            <textarea
              value={reportDetails}
              onChange={(e) => setReportDetails(e.target.value)}
              placeholder="Optional details for faculty reviewer..."
              className="w-full rounded border border-[var(--border)] bg-transparent px-2.5 py-1.5 text-[var(--text-primary)]"
              rows={2}
            />
            <button
              type="button"
              onClick={() => void handleReport()}
              className="rounded bg-[var(--accent)] px-3 py-1.5 text-white cursor-pointer"
            >
              Submit Report
            </button>
          </div>
        )}

        <p className="text-sm sm:text-base leading-relaxed text-[var(--text-primary)] whitespace-pre-wrap">
          {currentQuestion.prompt}
        </p>

        {currentQuestion.code_snippet && (
          <pre className="overflow-x-auto rounded-xl border border-[var(--border)] bg-black/25 p-4 text-xs font-mono text-[var(--text-primary)]">
            <code>{currentQuestion.code_snippet}</code>
          </pre>
        )}

        {currentQuestion.chart_spec && <AptitudeChartRenderer spec={currentQuestion.chart_spec} />}

        {/* Answer Controls */}
        {currentQuestion.question_type === "numerical" ? (
          <input
            type="number"
            step="any"
            disabled={Boolean(feedback)}
            value={numericalValue}
            onChange={(e) => setNumericalValue(e.target.value)}
            placeholder="Enter numerical answer"
            className="w-full max-w-xs rounded-lg border border-[var(--border)] bg-transparent px-3 py-2 text-sm text-[var(--text-primary)] font-mono"
          />
        ) : (
          <div className="space-y-2.5">
            {currentQuestion.options.map((opt) => {
              const isMulti = currentQuestion.question_type === "multi_select";
              const isSelected = isMulti ? selectedKeys.includes(opt.option_key) : selectedKey === opt.option_key;
              return (
                <button
                  key={opt.option_key}
                  type="button"
                  disabled={Boolean(feedback)}
                  onClick={() => {
                    if (isMulti) {
                      setSelectedKeys((prev) =>
                        prev.includes(opt.option_key)
                          ? prev.filter((k) => k !== opt.option_key)
                          : [...prev, opt.option_key],
                      );
                    } else {
                      setSelectedKey(opt.option_key);
                    }
                  }}
                  className={`w-full text-left rounded-xl border px-4 py-3 text-sm transition flex items-center gap-3 cursor-pointer ${
                    isSelected
                      ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--text-primary)]"
                      : "border-[var(--border)] hover:border-[var(--accent)]/50 text-[var(--text-primary)]"
                  }`}
                >
                  <span className="font-mono text-xs font-semibold text-[var(--accent)] w-6">{opt.option_key}</span>
                  <span>{opt.label}</span>
                </button>
              );
            })}
          </div>
        )}

        {/* Action Row */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <div className="flex items-center gap-2">
            {!feedback && (
              <>
                <button
                  type="button"
                  onClick={() => void handleSubmitCurrent(false)}
                  className="rounded-lg bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
                >
                  Submit Answer
                </button>
                <button
                  type="button"
                  onClick={() => void handleSubmitCurrent(true)}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-2 text-xs text-[var(--text-secondary)] cursor-pointer"
                >
                  <SkipForward className="h-3.5 w-3.5" /> Skip
                </button>
              </>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={idx === 0}
              onClick={() => setIdx((n) => Math.max(0, n - 1))}
              className="rounded-lg border border-[var(--border)] p-2 text-[var(--text-primary)] disabled:opacity-40 cursor-pointer"
              aria-label="Previous question"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={idx >= session.questions.length - 1}
              onClick={() => setIdx((n) => Math.min(session.questions.length - 1, n + 1))}
              className="rounded-lg border border-[var(--border)] p-2 text-[var(--text-primary)] disabled:opacity-40 cursor-pointer"
              aria-label="Next question"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Immediate Feedback & Explanation */}
        {feedback && (
          <div
            className={`rounded-xl border p-4 space-y-2 text-xs ${
              feedback.is_correct === true
                ? "border-emerald-500/40 bg-emerald-500/10"
                : feedback.is_correct === false
                ? "border-red-500/40 bg-red-500/10"
                : "border-[var(--border)] bg-[var(--surface)]/60"
            }`}
          >
            <div className="font-semibold flex items-center gap-2 text-[var(--text-primary)]">
              {feedback.is_correct === true ? (
                <><CheckCircle2 className="h-4 w-4 text-emerald-400" /> Correct!</>
              ) : feedback.is_correct === false ? (
                <><XCircle className="h-4 w-4 text-red-400" /> Incorrect</>
              ) : (
                "Skipped — added to Revision Queue"
              )}
              {feedback.updated_proficiency !== null && feedback.updated_proficiency !== undefined && (
                <span className="ml-auto font-mono text-[11px] text-[var(--text-secondary)]">
                  Proficiency: {feedback.updated_proficiency}% · Next Diff: {feedback.next_recommended_difficulty}/5
                </span>
              )}
            </div>
            {feedback.explanation && <p className="text-[var(--text-primary)] leading-relaxed">{feedback.explanation}</p>}
            {feedback.shortcut_methods.length > 0 && (
              <p className="text-[var(--text-secondary)]">
                <strong>Shortcut:</strong> {feedback.shortcut_methods.join(" · ")}
              </p>
            )}
            {feedback.alternative_methods.length > 0 && (
              <p className="text-[var(--text-secondary)]">
                <strong>Alternative:</strong> {feedback.alternative_methods.join(" · ")}
              </p>
            )}
            {feedback.mistake_type && (
              <p className="text-[var(--accent)]">
                <strong>Possible pattern ({feedback.mistake_confidence} confidence):</strong>{" "}
                {feedback.mistake_type.replace(/_/g, " ")} — {feedback.mistake_note}
              </p>
            )}
          </div>
        )}
      </div>

      {/* AI Aptitude Tutor Panel */}
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)]/70 backdrop-blur-md p-5 space-y-4 h-fit">
        <div className="flex items-center gap-2 text-sm font-semibold text-[var(--text-primary)]">
          <Sparkles className="h-4 w-4 text-[var(--accent)]" /> AI Aptitude Tutor
        </div>
        <p className="text-[11px] text-[var(--text-secondary)]">
          Progressive hints, shortcuts, and step-by-step guidance. Automatically disabled during scored mock tests,
          proctored assessments, and Arena matches.
        </p>
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["hint", "Hint"],
              ["step_by_step", "Steps"],
              ["shortcut", "Shortcut"],
              ["alternative", "Alt Method"],
              ["concept", "Concept"],
            ] as const
          ).map(([mode, label]) => (
            <button
              key={mode}
              type="button"
              disabled={tutorLoading}
              onClick={() => void handleAskTutor(mode)}
              className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-2.5 py-1 text-[11px] text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
            >
              {mode === "hint" ? <Lightbulb className="h-3 w-3" /> : <HelpCircle className="h-3 w-3" />} {label}
            </button>
          ))}
        </div>

        <div className="space-y-2 max-h-72 overflow-y-auto">
          {tutorMessages.map((m, i) => (
            <div key={i} className="rounded-lg border border-[var(--border)]/70 p-3 text-xs space-y-1">
              <div className="font-mono text-[10px] uppercase text-[var(--accent)]">
                {m.mode.replace(/_/g, " ")} · {m.provider}
              </div>
              <p className="text-[var(--text-primary)] whitespace-pre-wrap">{m.content}</p>
            </div>
          ))}
        </div>

        <div className="flex gap-2">
          <input
            value={tutorInput}
            onChange={(e) => setTutorInput(e.target.value)}
            placeholder="Ask follow-up..."
            className="flex-1 rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
          />
          <button
            type="button"
            disabled={tutorLoading || !tutorInput.trim()}
            onClick={() => void handleAskTutor("followup")}
            className="rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs text-white disabled:opacity-50 cursor-pointer"
          >
            Ask
          </button>
        </div>
      </div>
    </div>
  );
}
