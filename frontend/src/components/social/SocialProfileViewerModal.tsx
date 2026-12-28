import { useEffect, useState } from "react";
import {
  Ban,
  CheckCircle2,
  Flag,
  MessageSquare,
  ShieldAlert,
  UserCheck,
  UserPlus,
  X,
} from "lucide-react";
import { api } from "../../api/service";
import type { SocialPublicProfile } from "../../api/types";
import { resolveApiAssetUrl } from "../../api/client";
import { getStudentInitials } from "../../navigation/studentNavigation";

interface SocialProfileViewerModalProps {
  studentId: string | null;
  token: string;
  onClose: () => void;
  onMessageUser: (studentId: string) => void;
  onProfileActionComplete?: () => void;
}

export function SocialProfileViewerModal({
  studentId,
  token,
  onClose,
  onMessageUser,
  onProfileActionComplete,
}: SocialProfileViewerModalProps) {
  const [profile, setProfile] = useState<SocialPublicProfile | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!studentId) {
      setProfile(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .getSocialPublicProfile(studentId, token)
      .then((res) => {
        if (!cancelled) setProfile(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Unable to load profile.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [studentId, token]);

  if (!studentId) return null;

  const avatarSrc = resolveApiAssetUrl(profile?.profile_picture_url ?? null);

  async function handleConnect() {
    if (!profile || busy) return;
    setBusy(true);
    try {
      await api.sendSocialConnectionRequest(profile.id, undefined, token);
      const updated = await api.getSocialPublicProfile(profile.id, token);
      setProfile(updated);
      onProfileActionComplete?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send connection request.");
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleFollow() {
    if (!profile || busy) return;
    setBusy(true);
    try {
      const res = await api.toggleSocialFollow(profile.id, token);
      setProfile((prev) => (prev ? { ...prev, is_following: res.following } : prev));
      onProfileActionComplete?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update follow status.");
    } finally {
      setBusy(false);
    }
  }

  async function handleBlock() {
    if (!profile || busy) return;
    setBusy(true);
    try {
      await api.blockSocialUser(profile.id, token);
      onProfileActionComplete?.();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to block user.");
    } finally {
      setBusy(false);
    }
  }

  async function handleReport() {
    if (!profile || busy) return;
    setBusy(true);
    try {
      await api.submitSocialReport(
        { target_type: "user", target_id: profile.id, reason: "inappropriate_behavior" },
        token
      );
      setError("Report submitted for safety review.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit report.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Student profile details"
        className="lumina-glass-modal relative w-full max-w-2xl max-h-[85vh] overflow-y-auto rounded-2xl p-6 space-y-5"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Close profile modal"
          className="absolute right-4 top-4 rounded-lg p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
        >
          <X className="h-4 w-4" />
        </button>

        {loading && (
          <div className="py-12 text-center text-sm text-[var(--text-secondary)]">
            Loading profile...
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs text-[var(--text-primary)]">
            {error}
          </div>
        )}

        {profile && !loading && (
          <>
            <div className="flex flex-col sm:flex-row sm:items-center gap-4 border-b border-[var(--border)] pb-4">
              <div className="relative h-16 w-16 shrink-0 rounded-full border border-[var(--border)] overflow-hidden flex items-center justify-center bg-[var(--surface)] font-semibold text-lg text-[var(--text-primary)]">
                {avatarSrc ? (
                  <img
                    src={avatarSrc}
                    alt={profile.full_name}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  getStudentInitials(profile.full_name)
                )}
                {profile.is_online && (
                  <span
                    className="absolute bottom-0.5 right-0.5 h-3.5 w-3.5 rounded-full bg-emerald-500 ring-2 ring-[var(--bg2)]"
                    title="Online"
                  />
                )}
              </div>

              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <h2 className="text-xl font-semibold text-[var(--text-primary)]">
                    {profile.full_name}
                  </h2>
                  <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded-full border border-[var(--border)] text-[var(--text-secondary)]">
                    {profile.profile_visibility}
                  </span>
                </div>
                {profile.headline && (
                  <p className="text-sm text-[var(--text-secondary)]">{profile.headline}</p>
                )}
                <p className="text-xs text-[var(--text-secondary)]">
                  {[
                    profile.university,
                    profile.graduation_year ? `Class of ${profile.graduation_year}` : null,
                    profile.mutual_connections_count > 0
                      ? `${profile.mutual_connections_count} mutual connections`
                      : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </div>
            </div>

            {profile.connection_status !== "self" && (
              <div className="flex flex-wrap items-center gap-2">
                {profile.connection_status === "none" && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleConnect()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer disabled:opacity-50"
                  >
                    <UserPlus className="h-3.5 w-3.5" />
                    <span>Connect</span>
                  </button>
                )}
                {profile.connection_status === "pending_sent" && (
                  <span className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-secondary)]">
                    <UserCheck className="h-3.5 w-3.5" />
                    <span>Request Sent</span>
                  </span>
                )}
                {profile.connection_status === "connected" && (
                  <span className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                    <UserCheck className="h-3.5 w-3.5" />
                    <span>Connected</span>
                  </span>
                )}

                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleToggleFollow()}
                  className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface)] cursor-pointer"
                >
                  {profile.is_following ? "Following" : "Follow"}
                </button>

                {profile.can_message && (
                  <button
                    type="button"
                    onClick={() => {
                      onMessageUser(profile.id);
                      onClose();
                    }}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface)] cursor-pointer"
                  >
                    <MessageSquare className="h-3.5 w-3.5" />
                    <span>Message</span>
                  </button>
                )}

                <div className="ml-auto flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleReport()}
                    className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                    title="Report user"
                  >
                    <Flag className="h-3.5 w-3.5" />
                    <span>Report</span>
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleBlock()}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 px-2.5 py-1.5 text-[11px] text-rose-600 dark:text-rose-400 hover:bg-rose-500/10 cursor-pointer"
                    title="Block user"
                  >
                    <Ban className="h-3.5 w-3.5" />
                    <span>Block</span>
                  </button>
                </div>
              </div>
            )}

            {profile.restricted_notice ? (
              <div className="flex items-start gap-2.5 rounded-xl border border-[var(--border)] p-4 text-xs text-[var(--text-secondary)]">
                <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5 text-[var(--accent)]" />
                <span>{profile.restricted_notice}</span>
              </div>
            ) : (
              <>
                {profile.verified_skills.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="text-xs font-mono uppercase tracking-wider text-[var(--text-secondary)]">
                      Verified Skill Passport Highlights
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {profile.verified_skills.map((sk) => (
                        <span
                          key={sk.skill_name}
                          className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] px-2.5 py-1 text-xs text-[var(--text-primary)]"
                        >
                          <CheckCircle2
                            className={`h-3 w-3 ${
                              sk.verification_tier === "verified"
                                ? "text-emerald-500"
                                : "text-amber-500"
                            }`}
                          />
                          <span>{sk.skill_name}</span>
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {profile.achievements.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="text-xs font-mono uppercase tracking-wider text-[var(--text-secondary)]">
                      Achievements & Credentials
                    </h3>
                    <ul className="space-y-2">
                      {profile.achievements.map((ach) => (
                        <li
                          key={ach.id}
                          className="rounded-xl border border-[var(--border)] p-3 text-xs space-y-0.5"
                        >
                          <div className="font-semibold text-[var(--text-primary)]">
                            {ach.title}
                          </div>
                          <div className="text-[var(--text-secondary)]">
                            {ach.issuer_organization} · {ach.achievement_type}
                          </div>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {profile.recent_posts.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="text-xs font-mono uppercase tracking-wider text-[var(--text-secondary)]">
                      Recent Activity
                    </h3>
                    <ul className="space-y-2">
                      {profile.recent_posts.slice(0, 3).map((post) => (
                        <li
                          key={post.id}
                          className="rounded-xl border border-[var(--border)] p-3 text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
                            <span className="font-mono uppercase">{post.post_type.replaceAll("_", " ")}</span>
                            <span>{new Date(post.created_at).toLocaleDateString()}</span>
                          </div>
                          {post.title && (
                            <div className="font-semibold text-[var(--text-primary)]">{post.title}</div>
                          )}
                          <p className="text-[var(--text-secondary)] line-clamp-2">{post.content}</p>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
}
