import { useCallback, useEffect, useRef, useState } from "react";
import { Swords, Trophy, Users } from "lucide-react";
import { aptitudeApi } from "../../api/aptitudeService";
import { apiUrl, errorMessage } from "../../api/client";
import type { AptitudeCategory, ArenaMatchData, ArenaOverviewData } from "../../api/aptitudeTypes";
import { AptitudeChartRenderer } from "./AptitudeChartRenderer";

function getNowMs(): number {
  return Date.now();
}

interface AptitudeArenaViewProps {
  token: string;
  categories: AptitudeCategory[];
}

export function AptitudeArenaView({ token, categories }: AptitudeArenaViewProps) {
  const [overview, setOverview] = useState<ArenaOverviewData | null>(null);
  const [activeMatch, setActiveMatch] = useState<ArenaMatchData | null>(null);
  const [qIdx, setQIdx] = useState(0);
  const [opponentId, setOpponentId] = useState("");
  const [selectedCat, setSelectedCat] = useState("");
  const [roomName, setRoomName] = useState("");
  const [joinCode, setJoinCode] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const qStartRef = useRef<number>(0);

  const loadOverview = useCallback(async () => {
    try {
      const data = await aptitudeApi.getArenaOverview(token);
      setOverview(data);
    } catch (err) {
      setError(errorMessage(err, "Unable to load Aptitude Arena."));
    }
  }, [token]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  // Real-time WebSocket updates for active match
  useEffect(() => {
    if (!activeMatch || activeMatch.status !== "active") return;
    const wsBase = apiUrl.replace(/^http/i, "ws");
    const socket = new WebSocket(`${wsBase}/aptitude/arena/ws/${activeMatch.id}?token=${encodeURIComponent(token)}`);
    const heartbeat = window.setInterval(() => {
      if (socket.readyState === WebSocket.OPEN) socket.send("ping");
    }, 20000);
    socket.onmessage = () => {
      void aptitudeApi
        .getArenaMatch(activeMatch.id, token)
        .then((m) => setActiveMatch(m))
        .catch(() => undefined);
    };
    return () => {
      window.clearInterval(heartbeat);
      socket.close();
    };
  }, [activeMatch, token]);

  async function handleJoinRanked() {
    setError(null);
    try {
      const res = await aptitudeApi.joinMatchmaking(selectedCat || null, token);
      if (res.status === "matched" && res.match) {
        setActiveMatch(res.match);
        setQIdx(0);
        qStartRef.current = getNowMs();
        setStatusMsg("Ranked opponent found — match started!");
      } else {
        setStatusMsg(`Queued for ranked match (rating ${res.rating}). Timeout ${res.timeout_seconds ?? 60}s.`);
      }
      await loadOverview();
    } catch (err) {
      setError(errorMessage(err, "Matchmaking failed."));
    }
  }

  async function handleSendChallenge() {
    if (!opponentId.trim()) return;
    setError(null);
    try {
      await aptitudeApi.createArenaChallenge(
        { opponent_id: opponentId.trim(), category_id: selectedCat || null },
        token,
      );
      setStatusMsg("1v1 challenge sent!");
      setOpponentId("");
      await loadOverview();
    } catch (err) {
      setError(errorMessage(err, "Challenge could not be sent."));
    }
  }

  async function handleCreateRoom() {
    if (!roomName.trim()) return;
    setError(null);
    try {
      const room = await aptitudeApi.createRoom(
        { name: roomName.trim(), category_id: selectedCat || null },
        token,
      );
      setStatusMsg(`Created room "${room.name}" — Invite Code: ${room.invite_code}`);
      setRoomName("");
      await loadOverview();
    } catch (err) {
      setError(errorMessage(err, "Could not create room."));
    }
  }

  async function handleJoinRoom() {
    if (!joinCode.trim()) return;
    setError(null);
    try {
      const room = await aptitudeApi.joinRoom(joinCode.trim(), token);
      setStatusMsg(`Joined room "${room.name}".`);
      setJoinCode("");
      await loadOverview();
    } catch (err) {
      setError(errorMessage(err, "Could not join room."));
    }
  }

  async function handleStartRoom(roomId: string) {
    setError(null);
    try {
      const match = await aptitudeApi.startRoom(roomId, token);
      setActiveMatch(match);
      setQIdx(0);
      qStartRef.current = getNowMs();
    } catch (err) {
      setError(errorMessage(err, "Could not start room match."));
    }
  }

  async function handleRegisterTournament(tournamentId: string) {
    setError(null);
    try {
      const res = await aptitudeApi.registerTournament(tournamentId, token);
      if (res.match_id) {
        const match = await aptitudeApi.getArenaMatch(res.match_id, token);
        setActiveMatch(match);
        setQIdx(0);
        qStartRef.current = getNowMs();
      }
      await loadOverview();
    } catch (err) {
      setError(errorMessage(err, "Could not join tournament."));
    }
  }

  async function handleArenaAnswer(questionId: string, payload: Record<string, unknown>) {
    if (!activeMatch) return;
    try {
      await aptitudeApi.submitArenaAnswer(
        activeMatch.id,
        { question_id: questionId, answer_payload: payload, response_time_ms: Math.max(0, getNowMs() - qStartRef.current) },
        token,
      );
      const updated = await aptitudeApi.getArenaMatch(activeMatch.id, token);
      setActiveMatch(updated);
      if (qIdx < activeMatch.questions.length - 1) {
        setQIdx((n) => n + 1);
        qStartRef.current = getNowMs();
      }
    } catch (err) {
      setError(errorMessage(err, "Answer submission rejected."));
    }
  }

  if (activeMatch) {
    const q = activeMatch.questions[qIdx];
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)]/80 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="font-mono text-[10px] uppercase text-[var(--accent)]">
                Arena {activeMatch.mode} · {activeMatch.status}
              </div>
              <h3 className="text-lg font-medium text-[var(--text-primary)]">Live Match Scoreboard</h3>
            </div>
            <button
              type="button"
              onClick={() => {
                setActiveMatch(null);
                void loadOverview();
              }}
              className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs cursor-pointer"
            >
              Exit Arena View
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {activeMatch.participants.map((p) => (
              <div key={p.student_id} className="rounded-xl border border-[var(--border)] p-3 flex justify-between text-xs">
                <div>
                  <div className="font-semibold text-[var(--text-primary)]">{p.full_name}</div>
                  <div className="text-[var(--text-secondary)]">
                    Answered: {p.answered_count}/{activeMatch.questions.length} · Correct: {p.correct_count}
                  </div>
                </div>
                <div className="text-right font-mono font-semibold text-[var(--accent)]">{p.score} pts</div>
              </div>
            ))}
          </div>

          {error && <div className="text-xs text-red-400">{error}</div>}

          {activeMatch.status === "active" && q && (
            <div className="space-y-4 pt-3 border-t border-[var(--border)]/70">
              <div className="font-mono text-[11px] text-[var(--text-secondary)]">
                Q{qIdx + 1} / {activeMatch.questions.length} · {q.category_name} · {q.topic_name}
              </div>
              <p className="text-sm sm:text-base text-[var(--text-primary)]">{q.prompt}</p>
              {q.chart_spec && <AptitudeChartRenderer spec={q.chart_spec} />}
              <div className="space-y-2">
                {q.options.map((opt) => (
                  <button
                    key={opt.option_key}
                    type="button"
                    onClick={() => void handleArenaAnswer(q.id, { key: opt.option_key })}
                    className="w-full text-left rounded-xl border border-[var(--border)] hover:border-[var(--accent)] px-4 py-3 text-sm flex gap-3 cursor-pointer"
                  >
                    <span className="font-mono text-xs text-[var(--accent)]">{opt.option_key}</span>
                    <span className="text-[var(--text-primary)]">{opt.label}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {activeMatch.status === "completed" && (
            <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-xs text-[var(--text-primary)]">
              Match completed! Server-authoritative winner:{" "}
              <strong>
                {activeMatch.participants.find((p) => p.student_id === activeMatch.winner_id)?.full_name ?? "Draw"}
              </strong>
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2 text-xs text-red-400">{error}</div>}
      {statusMsg && <div className="rounded-lg border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-4 py-2 text-xs text-[var(--accent)]">{statusMsg}</div>}

      {/* My Rating Summary */}
      {overview && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
            <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Elo Rating</div>
            <div className="text-2xl font-semibold text-[var(--accent)]">{overview.my_rating.rating}</div>
            <div className="text-xs text-[var(--text-secondary)]">
              {overview.my_rating.is_ranked
                ? "Ranked"
                : `Unranked (${overview.my_rating.placement_matches_played}/5 placements)`}
            </div>
          </div>
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
            <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Record</div>
            <div className="text-xl font-semibold text-[var(--text-primary)]">
              {overview.my_rating.wins}W · {overview.my_rating.losses}L · {overview.my_rating.draws}D
            </div>
          </div>
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
            <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Peak Rating</div>
            <div className="text-xl font-semibold text-[var(--text-primary)]">{overview.my_rating.peak_rating}</div>
          </div>
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-4">
            <div className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">Win Streak</div>
            <div className="text-xl font-semibold text-[var(--text-primary)]">{overview.my_rating.current_streak}</div>
          </div>
        </div>
      )}

      {/* Ranked Matchmaking, 1v1, Private Rooms */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)] flex items-center gap-2">
            <Swords className="h-4 w-4 text-[var(--accent)]" /> Ranked Matchmaking
          </h3>
          <select
            value={selectedCat}
            onChange={(e) => setSelectedCat(e.target.value)}
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs text-[var(--text-primary)]"
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => void handleJoinRanked()}
            className="w-full rounded-lg bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
          >
            Find Ranked Match
          </button>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">1v1 Direct Challenge</h3>
          <input
            value={opponentId}
            onChange={(e) => setOpponentId(e.target.value)}
            placeholder="Opponent Student UUID"
            className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2 text-xs text-[var(--text-primary)]"
          />
          <button
            type="button"
            onClick={() => void handleSendChallenge()}
            className="w-full rounded-lg border border-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent)] cursor-pointer"
          >
            Challenge Student
          </button>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-primary)] flex items-center gap-2">
            <Users className="h-4 w-4 text-[var(--accent)]" /> Private Rooms
          </h3>
          <div className="flex gap-2">
            <input
              value={roomName}
              onChange={(e) => setRoomName(e.target.value)}
              placeholder="Room name"
              className="flex-1 rounded-lg border border-[var(--border)] bg-transparent px-2.5 py-1.5 text-xs text-[var(--text-primary)]"
            />
            <button type="button" onClick={() => void handleCreateRoom()} className="rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs text-white cursor-pointer">
              Create
            </button>
          </div>
          <div className="flex gap-2">
            <input
              value={joinCode}
              onChange={(e) => setJoinCode(e.target.value)}
              placeholder="Invite code"
              className="flex-1 rounded-lg border border-[var(--border)] bg-transparent px-2.5 py-1.5 text-xs font-mono text-[var(--text-primary)]"
            />
            <button type="button" onClick={() => void handleJoinRoom()} className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs cursor-pointer">
              Join
            </button>
          </div>
        </div>
      </div>

      {/* My Rooms & Tournaments */}
      {overview && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
            <h3 className="text-sm font-semibold text-[var(--text-primary)] flex items-center gap-2">
              <Trophy className="h-4 w-4 text-[var(--accent)]" /> Scheduled Tournaments
            </h3>
            {overview.tournaments.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">No active tournaments right now.</p>
            ) : (
              overview.tournaments.map((t) => (
                <div key={t.id} className="rounded-lg border border-[var(--border)]/60 p-3 flex items-center justify-between text-xs gap-2">
                  <div>
                    <div className="font-medium text-[var(--text-primary)]">{t.title}</div>
                    <div className="text-[var(--text-secondary)]">
                      {t.question_count} Qs · {t.duration_minutes} min · {t.status}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleRegisterTournament(t.id)}
                    className="rounded bg-[var(--accent)] px-3 py-1.5 text-white cursor-pointer"
                  >
                    {t.is_registered ? "Enter" : "Register"}
                  </button>
                </div>
              ))
            )}
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-3">
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">Arena Leaderboard (Real Ratings)</h3>
            {overview.leaderboard.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">No rated matches recorded yet.</p>
            ) : (
              <div className="space-y-1.5 text-xs">
                {overview.leaderboard.slice(0, 10).map((row) => (
                  <div key={row.student_id} className="flex justify-between border-b border-[var(--border)]/40 py-1.5">
                    <span className="text-[var(--text-primary)]">
                      <span className="font-mono text-[var(--accent)] mr-2">#{row.rank}</span>
                      {row.full_name}
                    </span>
                    <span className="font-mono text-[var(--text-secondary)]">{row.rating} · {row.wins}W/{row.losses}L</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {overview && overview.my_rooms.length > 0 && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)]/70 p-5 space-y-2 text-xs">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">Your Private Rooms</h3>
          {overview.my_rooms.map((r) => (
            <div key={r.id} className="flex items-center justify-between border-b border-[var(--border)]/40 py-2">
              <div>
                <span className="font-medium text-[var(--text-primary)]">{r.name}</span>{" "}
                <span className="font-mono text-[var(--accent)]">[{r.invite_code}]</span> · {r.member_count} members · {r.status}
              </div>
              {r.status === "waiting" && (
                <button
                  type="button"
                  onClick={() => void handleStartRoom(r.id)}
                  className="rounded bg-[var(--accent)] px-3 py-1 text-white cursor-pointer"
                >
                  Start Match
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
