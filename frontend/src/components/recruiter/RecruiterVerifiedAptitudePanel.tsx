import { useState } from "react";
import { ShieldCheck, Search } from "lucide-react";
import { aptitudeApi } from "../../api/aptitudeService";
import { errorMessage } from "../../api/client";
import type { RecruiterVerifiedAptitude } from "../../api/aptitudeTypes";

export function RecruiterVerifiedAptitudePanel({ token }: { token: string }) {
  const [studentId, setStudentId] = useState("");
  const [result, setResult] = useState<RecruiterVerifiedAptitude | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleLookup() {
    const trimmed = studentId.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await aptitudeApi.getRecruiterVerified(trimmed, token);
      setResult(data);
    } catch (err) {
      setError(errorMessage(err, "Unable to fetch verified aptitude evidence."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section
      data-testid="recruiter-verified-aptitude"
      className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/75 p-4 space-y-3 text-xs"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-semibold text-[var(--text-primary)]">
          <ShieldCheck className="h-4 w-4 text-[var(--accent)]" />
          Verified Aptitude Evidence Lookup (Consent-Gated)
        </div>
        <span className="font-mono text-[10px] text-[var(--text-secondary)]">
          Matching formula weights remain strictly unchanged · Practice history & proctoring raw data excluded
        </span>
      </div>

      <div className="flex flex-wrap gap-2">
        <input
          value={studentId}
          onChange={(e) => setStudentId(e.target.value)}
          placeholder="Candidate Student UUID"
          className="flex-1 min-w-[240px] rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 font-mono text-xs text-[var(--text-primary)]"
        />
        <button
          type="button"
          disabled={loading || !studentId.trim()}
          onClick={() => void handleLookup()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3.5 py-1.5 text-white font-medium disabled:opacity-50 cursor-pointer"
        >
          <Search className="h-3.5 w-3.5" /> {loading ? "Checking..." : "Lookup Verified Evidence"}
        </button>
      </div>

      {error && <div className="text-red-400">{error}</div>}

      {result && !result.consent_granted && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-amber-400">
          Candidate has not granted recruiter evidence consent. No aptitude records are disclosed.
        </div>
      )}

      {result && result.consent_granted && result.verified_assessments.length === 0 && (
        <div className="text-[var(--text-secondary)]">
          Consent granted, but no verified proctored aptitude assessments are recorded for this candidate yet.
        </div>
      )}

      {result && result.consent_granted && result.verified_assessments.length > 0 && (
        <div className="space-y-2">
          {result.verified_assessments.map((a) => (
            <div key={a.assessment_id} className="rounded-lg border border-[var(--border)]/70 p-3 space-y-1.5">
              <div className="flex flex-wrap justify-between gap-2">
                <strong className="text-[var(--text-primary)]">{a.title}</strong>
                <span className="font-mono font-semibold text-[var(--accent)]">
                  {a.percentage}% ({a.raw_score}/{a.max_score})
                </span>
              </div>
              <div className="font-mono text-[10px] text-[var(--text-secondary)]">
                Provenance: {a.provenance} · Status: {a.verification_status} · Duration: {a.duration_seconds}s
                {a.evidence_id ? ` · Evidence ID: ${a.evidence_id}` : ""}
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {Object.entries(a.category_breakdown || {}).map(([cat, stats]) => (
                  <span key={cat} className="rounded border border-[var(--border)] px-2 py-0.5 font-mono text-[10px]">
                    {cat}: {stats.percentage}% ({stats.correct}/{stats.total})
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
