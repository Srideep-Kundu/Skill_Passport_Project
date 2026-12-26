import { useCallback, useEffect, useState } from "react";
import {
  Check,
  MessageSquare,
  Search,
  Sparkles,
  UserCheck,
  UserMinus,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api } from "../../api/service";
import { resolveApiAssetUrl } from "../../api/client";
import type { SocialNetworkOverview, SocialNetworkUser } from "../../api/types";
import { getStudentInitials } from "../../navigation/studentNavigation";

type NetworkTab =
  | "suggested"
  | "connections"
  | "received"
  | "sent"
  | "followers"
  | "following";

interface SocialNetworkViewProps {
  token: string;
  onOpenProfile: (studentId: string) => void;
  onMessageUser: (studentId: string) => void;
}

export function SocialNetworkView({
  token,
  onOpenProfile,
  onMessageUser,
}: SocialNetworkViewProps) {
  const [activeTab, setActiveTab] = useState<NetworkTab>("suggested");
  const [searchQuery, setSearchQuery] = useState("");
  const [overview, setOverview] = useState<SocialNetworkOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [connectTarget, setConnectTarget] = useState<SocialNetworkUser | null>(null);
  const [connectNote, setConnectNote] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadNetwork = useCallback(
    async (q?: string) => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.getSocialNetwork(q, token);
        setOverview(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load network.");
      } finally {
        setLoading(false);
      }
    },
    [token]
  );

  useEffect(() => {
    void loadNetwork(searchQuery || undefined);
  }, [loadNetwork, searchQuery]);

  async function handleSendConnection() {
    if (!connectTarget) return;
    setBusyId(connectTarget.id);
    try {
      await api.sendSocialConnectionRequest(
        connectTarget.id,
        connectNote.trim() || undefined,
        token
      );
      setConnectTarget(null);
      setConnectNote("");
      await loadNetwork(searchQuery || undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to send connection request.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleConnectionAction(
    connectionId: string,
    action: "accept" | "decline" | "cancel" | "remove"
  ) {
    setBusyId(connectionId);
    try {
      await api.actSocialConnection(connectionId, action, token);
      await loadNetwork(searchQuery || undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleRemoveByUser(userId: string) {
    setBusyId(userId);
    try {
      await api.removeSocialConnectionByUser(userId, token);
      await loadNetwork(searchQuery || undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to remove connection.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleToggleFollow(userId: string) {
    setBusyId(userId);
    try {
      await api.toggleSocialFollow(userId, token);
      await loadNetwork(searchQuery || undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update follow status.");
    } finally {
      setBusyId(null);
    }
  }

  const tabs: Array<{ id: NetworkTab; label: string; count: number }> = [
    { id: "suggested", label: "Suggested Connections", count: overview?.suggested.length ?? 0 },
    { id: "connections", label: "My Connections", count: overview?.connections.length ?? 0 },
    { id: "received", label: "Received Requests", count: overview?.received_requests.length ?? 0 },
    { id: "sent", label: "Sent Requests", count: overview?.sent_requests.length ?? 0 },
    { id: "followers", label: "Followers", count: overview?.followers.length ?? 0 },
    { id: "following", label: "Following", count: overview?.following.length ?? 0 },
  ];

  function renderUserCard(user: SocialNetworkUser) {
    const avatarSrc = resolveApiAssetUrl(user.profile_picture_url ?? null);
    return (
      <div
        key={user.id}
        className="rounded-2xl border border-[var(--border)] p-4 flex flex-col justify-between gap-4 transition-colors hover:border-[var(--accent)]/40"
      >
        <div className="space-y-3">
          <div className="flex items-start gap-3">
            <button
              type="button"
              onClick={() => onOpenProfile(user.id)}
              className="relative h-12 w-12 shrink-0 rounded-full border border-[var(--border)] overflow-hidden flex items-center justify-center bg-[var(--surface)] text-sm font-semibold text-[var(--text-primary)] cursor-pointer"
            >
              {avatarSrc ? (
                <img src={avatarSrc} alt={user.full_name} className="h-full w-full object-cover" />
              ) : (
                getStudentInitials(user.full_name)
              )}
              {user.is_online && (
                <span className="absolute bottom-0 right-0 h-3 w-3 rounded-full bg-emerald-500 ring-2 ring-[var(--bg2)]" />
              )}
            </button>
            <div className="min-w-0 flex-1">
              <button
                type="button"
                onClick={() => onOpenProfile(user.id)}
                className="text-left text-sm font-semibold text-[var(--text-primary)] hover:underline truncate block w-full cursor-pointer"
              >
                {user.full_name}
              </button>
              <p className="text-xs text-[var(--text-secondary)] truncate">
                {user.headline || user.university || "Lumina Intel Student"}
              </p>
              <div className="mt-1 flex items-center gap-2 text-[11px] text-[var(--text-secondary)]">
                {user.university && <span className="truncate">{user.university}</span>}
                {user.mutual_connections_count > 0 && (
                  <span>· {user.mutual_connections_count} mutual</span>
                )}
              </div>
            </div>
          </div>

          {user.recommendation_reasons.length > 0 && (
            <div className="space-y-1">
              {user.recommendation_reasons.map((reason, idx) => (
                <div
                  key={idx}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--accent)]/25 bg-[var(--accent)]/5 px-2.5 py-1 text-[11px] text-[var(--text-primary)] mr-1.5"
                >
                  <Sparkles className="h-3 w-3 text-[var(--accent)] shrink-0" />
                  <span>{reason}</span>
                </div>
              ))}
            </div>
          )}

          {user.top_skills.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {user.top_skills.slice(0, 4).map((sk) => (
                <span
                  key={sk}
                  className="rounded-full border border-[var(--border)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)]"
                >
                  {sk}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border)]">
          {user.connection_status === "none" && (
            <button
              type="button"
              disabled={busyId === user.id}
              onClick={() => {
                setConnectTarget(user);
                setConnectNote("");
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer"
            >
              <UserPlus className="h-3.5 w-3.5" />
              <span>Connect</span>
            </button>
          )}
          {user.connection_status === "pending_sent" && (
            <button
              type="button"
              disabled={busyId === user.connection_id}
              onClick={() =>
                user.connection_id && void handleConnectionAction(user.connection_id, "cancel")
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
            >
              <span>Cancel Request</span>
            </button>
          )}
          {user.connection_status === "connected" && (
            <>
              <button
                type="button"
                onClick={() => onMessageUser(user.id)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer"
              >
                <MessageSquare className="h-3.5 w-3.5" />
                <span>Message</span>
              </button>
              <button
                type="button"
                disabled={busyId === user.id}
                onClick={() => void handleRemoveByUser(user.id)}
                className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-xs text-[var(--text-secondary)] hover:text-rose-500 cursor-pointer"
                title="Remove connection"
              >
                <UserMinus className="h-3.5 w-3.5" />
                <span>Remove</span>
              </button>
            </>
          )}

          <button
            type="button"
            disabled={busyId === user.id}
            onClick={() => void handleToggleFollow(user.id)}
            className="ml-auto rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface)] cursor-pointer"
          >
            {user.is_following ? "Following" : "Follow"}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Search and Discovery Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="relative flex-1 max-w-md">
          <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-[var(--text-secondary)]" />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by name, university, skills, or career interests..."
            className="w-full rounded-xl border border-[var(--border)] bg-transparent pl-9 pr-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] focus:outline-none focus:border-[var(--accent)]"
          />
        </div>
        <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
          <Users className="h-4 w-4 text-[var(--accent)]" />
          <span>{overview?.connections.length ?? 0} connections</span>
        </div>
      </div>

      {/* Internal Network Sub-Views */}
      <div className="flex flex-wrap gap-2 border-b border-[var(--border)] pb-3">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium border transition-colors cursor-pointer ${
              activeTab === tab.id
                ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                : "border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            <span>{tab.label}</span>
            <span className="font-mono text-[11px] opacity-80">{tab.count}</span>
          </button>
        ))}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-600 dark:text-rose-300">
          {error}
        </div>
      )}

      {loading && !overview ? (
        <div className="py-12 text-center text-sm text-[var(--text-secondary)]">
          Loading intelligent recommendations and network...
        </div>
      ) : (
        <>
          {activeTab === "suggested" && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {overview?.suggested.length ? (
                overview.suggested.map(renderUserCard)
              ) : (
                <div className="col-span-full rounded-2xl border border-[var(--border)] p-8 text-center text-xs text-[var(--text-secondary)]">
                  No new peer recommendations matched your filters right now.
                </div>
              )}
            </div>
          )}

          {activeTab === "connections" && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {overview?.connections.length ? (
                overview.connections.map(renderUserCard)
              ) : (
                <div className="col-span-full rounded-2xl border border-[var(--border)] p-8 text-center text-xs text-[var(--text-secondary)]">
                  You haven&apos;t added any connections yet. Explore Suggested Connections to grow your circle.
                </div>
              )}
            </div>
          )}

          {activeTab === "received" && (
            <div className="space-y-3">
              {overview?.received_requests.length ? (
                overview.received_requests.map((req) => (
                  <div
                    key={req.id}
                    className="rounded-2xl border border-[var(--border)] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                  >
                    <div className="space-y-1">
                      <button
                        type="button"
                        onClick={() => onOpenProfile(req.requester.id)}
                        className="text-sm font-semibold text-[var(--text-primary)] hover:underline cursor-pointer"
                      >
                        {req.requester.full_name}
                      </button>
                      <p className="text-xs text-[var(--text-secondary)]">
                        {req.requester.headline || req.requester.university || "Lumina Intel Student"}
                      </p>
                      {req.message && (
                        <p className="mt-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs italic text-[var(--text-primary)]">
                          &ldquo;{req.message}&rdquo;
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        disabled={busyId === req.id}
                        onClick={() => void handleConnectionAction(req.id, "accept")}
                        className="inline-flex items-center gap-1 rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
                      >
                        <Check className="h-3.5 w-3.5" />
                        <span>Accept</span>
                      </button>
                      <button
                        type="button"
                        disabled={busyId === req.id}
                        onClick={() => void handleConnectionAction(req.id, "decline")}
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                      >
                        <X className="h-3.5 w-3.5" />
                        <span>Decline</span>
                      </button>
                    </div>
                  </div>
                ))
              ) : (
                <div className="rounded-2xl border border-[var(--border)] p-8 text-center text-xs text-[var(--text-secondary)]">
                  No pending incoming connection requests.
                </div>
              )}
            </div>
          )}

          {activeTab === "sent" && (
            <div className="space-y-3">
              {overview?.sent_requests.length ? (
                overview.sent_requests.map((req) => (
                  <div
                    key={req.id}
                    className="rounded-2xl border border-[var(--border)] p-4 flex items-center justify-between gap-4"
                  >
                    <div>
                      <button
                        type="button"
                        onClick={() => onOpenProfile(req.recipient.id)}
                        className="text-sm font-semibold text-[var(--text-primary)] hover:underline cursor-pointer"
                      >
                        {req.recipient.full_name}
                      </button>
                      <p className="text-xs text-[var(--text-secondary)]">
                        {req.recipient.headline || req.recipient.university || "Student"}
                      </p>
                      {req.message && (
                        <p className="mt-1 text-xs text-[var(--text-secondary)]">
                          Note: {req.message}
                        </p>
                      )}
                    </div>
                    <button
                      type="button"
                      disabled={busyId === req.id}
                      onClick={() => void handleConnectionAction(req.id, "cancel")}
                      className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                    >
                      <UserCheck className="h-3.5 w-3.5" />
                      <span>Cancel</span>
                    </button>
                  </div>
                ))
              ) : (
                <div className="rounded-2xl border border-[var(--border)] p-8 text-center text-xs text-[var(--text-secondary)]">
                  No pending outgoing connection requests.
                </div>
              )}
            </div>
          )}

          {activeTab === "followers" && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {overview?.followers.length ? (
                overview.followers.map(renderUserCard)
              ) : (
                <div className="col-span-full rounded-2xl border border-[var(--border)] p-8 text-center text-xs text-[var(--text-secondary)]">
                  No followers yet.
                </div>
              )}
            </div>
          )}

          {activeTab === "following" && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {overview?.following.length ? (
                overview.following.map(renderUserCard)
              ) : (
                <div className="col-span-full rounded-2xl border border-[var(--border)] p-8 text-center text-xs text-[var(--text-secondary)]">
                  You are not following anyone yet.
                </div>
              )}
            </div>
          )}
        </>
      )}

      {/* Personalized Connection Request Modal */}
      {connectTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4"
          onClick={() => setConnectTarget(null)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Send connection request"
            className="lumina-glass-modal w-full max-w-md rounded-2xl p-6 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-[var(--text-primary)]">
                Connect with {connectTarget.full_name}
              </h3>
              <button
                type="button"
                onClick={() => setConnectTarget(null)}
                className="text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              Add an optional personalized note introducing shared interests or projects.
            </p>
            <textarea
              rows={3}
              maxLength={500}
              value={connectNote}
              onChange={(e) => setConnectNote(e.target.value)}
              placeholder="Hi! Saw your verified skills and would love to connect..."
              className="w-full rounded-xl border border-[var(--border)] bg-transparent p-3 text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConnectTarget(null)}
                className="rounded-lg border border-[var(--border)] px-3.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={busyId === connectTarget.id}
                onClick={() => void handleSendConnection()}
                className="rounded-lg bg-[var(--accent)] px-4 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer"
              >
                Send Invitation
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
