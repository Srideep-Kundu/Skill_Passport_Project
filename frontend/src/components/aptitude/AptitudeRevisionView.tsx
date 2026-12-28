import { useCallback, useEffect, useState } from "react";
import { Bookmark, Check, RotateCcw } from "lucide-react";
import { aptitudeApi } from "../../api/aptitudeService";
import { errorMessage } from "../../api/client";
import type { AptitudeRevisionItem } from "../../api/aptitudeTypes";

interface AptitudeRevisionViewProps {
  token: string;
  onPracticeSimilar: () => void;
}

const FILTERS = [
  { id: "all", label: "All" },
  { id: "due", label: "Scheduled Due" },
  { id: "incorrect", label: "Incorrect" },
  { id: "skipped", label: "Skipped" },
  { id: "bookmarked", label: "Bookmarked" },
];

export function AptitudeRevisionView({ token, onPracticeSimilar }: AptitudeRevisionViewProps) {
  const [filterBy, setFilterBy] = useState("all");
  const [items, setItems] = useState<AptitudeRevisionItem[]>([]);
  const [revealed, setRevealed] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await aptitudeApi.getRevisionQueue(filterBy, token);
      setItems(res.items);
    } catch (err) {
      setError(errorMessage(err, "Unable to load revision queue."));
    } finally {
      setLoading(false);
    }
  }, [filterBy, token]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  async function handleReview(qId: string, recalled: boolean, understood?: boolean) {
    try {
      await aptitudeApi.updateRevisionItem(qId, { recalled_correctly: recalled, understood }, token);
      await loadQueue();
    } catch (err) {
      setError(errorMessage(err, "Could not update revision status."));
    }
  }

  async function handleRemoveBookmark(qId: string) {
    try {
      await aptitudeApi.toggleBookmark(qId, "", token);
      await loadQueue();
    } catch (err) {
      setError(errorMessage(err, "Could not remove bookmark."));
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setFilterBy(f.id)}
              className={`rounded-full border px-3 py-1 text-xs cursor-pointer transition ${
                filterBy === f.id
                  ? "border-[var(--accent)] bg-[var(--accent)]/15 text-[var(--accent)] font-medium"
                  : "border-[var(--border)] text-[var(--text-secondary)]"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={onPracticeSimilar}
          className="rounded-lg border border-[var(--accent)] px-3 py-1.5 text-xs text-[var(--accent)] cursor-pointer"
        >
          Practice Similar Questions
        </button>
      </div>

      {error && <div className="text-xs text-red-400">{error}</div>}

      {loading ? (
        <div className="h-32 rounded-xl border border-[var(--border)] animate-pulse" />
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/60 p-8 text-center text-xs text-[var(--text-secondary)]">
          No items in this revision filter yet. Bookmarked, skipped, and incorrectly answered questions appear here with SM-2 spaced repetition schedules.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div key={item.question_id} className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">
                  {item.category_name} · {item.topic_name} · {item.difficulty_label} · {item.reason}
                </div>
                <div className="font-mono text-[10px] text-[var(--accent)]">
                  Interval: {item.interval_days}d · Reps: {item.repetitions}
                </div>
              </div>
              <p className="text-sm text-[var(--text-primary)]">{item.prompt}</p>

              {revealed[item.question_id] && (
                <div className="rounded-lg border border-[var(--border)]/70 bg-black/15 p-3 text-[var(--text-secondary)]">
                  <strong>Explanation:</strong> {item.explanation}
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setRevealed((p) => ({ ...p, [item.question_id]: !p[item.question_id] }))}
                  className="rounded border border-[var(--border)] px-2.5 py-1 text-[var(--text-primary)] cursor-pointer"
                >
                  {revealed[item.question_id] ? "Hide Explanation" : "Review Explanation"}
                </button>
                <button
                  type="button"
                  onClick={() => void handleReview(item.question_id, true, true)}
                  className="inline-flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-emerald-400 cursor-pointer"
                >
                  <Check className="h-3 w-3" /> Mark Understood
                </button>
                <button
                  type="button"
                  onClick={() => void handleReview(item.question_id, false, false)}
                  className="inline-flex items-center gap-1 rounded border border-amber-500/40 px-2.5 py-1 text-amber-400 cursor-pointer"
                >
                  <RotateCcw className="h-3 w-3" /> Review Again Tomorrow
                </button>
                {item.is_bookmarked && (
                  <button
                    type="button"
                    onClick={() => void handleRemoveBookmark(item.question_id)}
                    className="inline-flex items-center gap-1 rounded border border-[var(--border)] px-2.5 py-1 text-[var(--text-secondary)] cursor-pointer"
                  >
                    <Bookmark className="h-3 w-3" /> Remove Bookmark
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
