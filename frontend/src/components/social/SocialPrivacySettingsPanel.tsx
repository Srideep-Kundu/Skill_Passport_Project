import { useEffect, useState } from "react";
import { Ban, Shield, UserCheck } from "lucide-react";
import { api } from "../../api/service";
import type {
  SocialBlockedUser,
  SocialPrivacyPreferences,
  SocialPrivacyPreferencesUpdate,
} from "../../api/types";

interface SocialPrivacySettingsPanelProps {
  token: string;
}

export function SocialPrivacySettingsPanel({ token }: SocialPrivacySettingsPanelProps) {
  const [prefs, setPrefs] = useState<SocialPrivacyPreferences | null>(null);
  const [blockedUsers, setBlockedUsers] = useState<SocialBlockedUser[]>([]);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    api.getSocialPrivacy(token).then(setPrefs).catch(() => undefined);
    api.getSocialBlockedUsers(token).then(setBlockedUsers).catch(() => undefined);
  }, [token]);

  async function updatePref(patch: SocialPrivacyPreferencesUpdate) {
    setSaving(true);
    setMessage(null);
    try {
      const updated = await api.updateSocialPrivacy(patch, token);
      setPrefs(updated);
      setMessage("Social privacy settings updated.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed to save social preferences.");
    } finally {
      setSaving(false);
    }
  }

  async function handleUnblock(studentId: string) {
    await api.unblockSocialUser(studentId, token);
    setBlockedUsers((prev) => prev.filter((u) => u.student_id !== studentId));
    setMessage("User unblocked.");
  }

  if (!prefs) return null;

  return (
    <div className="space-y-6">
      <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-[var(--accent)]" />
            <h3
              className="text-lg font-normal text-[var(--text-primary)]"
              style={{ fontFamily: "var(--font-display)" }}
            >
              Social Privacy &amp; Discoverability
            </h3>
          </div>
          {message && <span className="text-xs text-[var(--accent)]">{message}</span>}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <label className="space-y-1.5">
            <span className="block font-medium text-[var(--text-primary)]">Profile Visibility</span>
            <select
              disabled={saving}
              value={prefs.profile_visibility}
              onChange={(e) =>
                void updatePref({
                  profile_visibility: e.target.value as SocialPrivacyPreferences["profile_visibility"],
                })
              }
              className="lumina-elevated w-full rounded-lg border border-[var(--border)] px-3 py-2 text-xs text-[var(--text-primary)]"
            >
              <option value="public">Public (Lumina Network)</option>
              <option value="institution">Same Institution</option>
              <option value="connections">Connections Only</option>
              <option value="private">Private</option>
            </select>
          </label>

          <label className="space-y-1.5">
            <span className="block font-medium text-[var(--text-primary)]">
              Profile Picture Visibility
            </span>
            <select
              disabled={saving}
              value={prefs.avatar_visibility ?? "private"}
              onChange={(e) =>
                void updatePref({
                  avatar_visibility: e.target.value as SocialPrivacyPreferences["avatar_visibility"],
                })
              }
              className="lumina-elevated w-full rounded-lg border border-[var(--border)] px-3 py-2 text-xs text-[var(--text-primary)]"
            >
              <option value="private">Private (Only Me)</option>
              <option value="connections">Connections Only</option>
              <option value="public">Authenticated Student Network</option>
              <option value="institution" disabled>
                Same Institution (Verification Required)
              </option>
            </select>
            <span className="block text-[var(--text-secondary)]">
              Profile visibility restrictions also apply.
            </span>
          </label>

          <label className="space-y-1.5">
            <span className="block font-medium text-[var(--text-primary)]">Default Post Audience</span>
            <select
              disabled={saving}
              value={prefs.default_post_visibility}
              onChange={(e) =>
                void updatePref({
                  default_post_visibility: e.target.value as SocialPrivacyPreferences["default_post_visibility"],
                })
              }
              className="lumina-elevated w-full rounded-lg border border-[var(--border)] px-3 py-2 text-xs text-[var(--text-primary)]"
            >
              <option value="public">Public (Platform)</option>
              <option value="connections">Connections Only</option>
              <option value="institution">Institution Only</option>
              <option value="private">Private</option>
            </select>
          </label>

          <label className="space-y-1.5">
            <span className="block font-medium text-[var(--text-primary)]">Connection Requests</span>
            <select
              disabled={saving}
              value={prefs.connection_request_policy}
              onChange={(e) =>
                void updatePref({
                  connection_request_policy: e.target.value as SocialPrivacyPreferences["connection_request_policy"],
                })
              }
              className="lumina-elevated w-full rounded-lg border border-[var(--border)] px-3 py-2 text-xs text-[var(--text-primary)]"
            >
              <option value="everyone">Everyone</option>
              <option value="same_institution">Same Institution Only</option>
              <option value="mutual_connections">Mutual Connections Only</option>
              <option value="nobody">Nobody</option>
            </select>
          </label>

          <label className="space-y-1.5">
            <span className="block font-medium text-[var(--text-primary)]">Who Can Message You</span>
            <select
              disabled={saving}
              value={prefs.message_policy}
              onChange={(e) =>
                void updatePref({
                  message_policy: e.target.value as SocialPrivacyPreferences["message_policy"],
                })
              }
              className="lumina-elevated w-full rounded-lg border border-[var(--border)] px-3 py-2 text-xs text-[var(--text-primary)]"
            >
              <option value="everyone">Everyone</option>
              <option value="message_requests">Connections + Message Requests</option>
              <option value="connections_only">Connections Only</option>
              <option value="nobody">Nobody</option>
            </select>
          </label>
        </div>

        <div className="space-y-2.5 pt-2 border-t border-[var(--border)] text-xs">
          {[
            {
              key: "discoverable" as const,
              label: "Appear in Intelligent Networking suggestions",
              val: prefs.discoverable,
            },
            {
              key: "show_activity_status" as const,
              label: "Show online presence indicator",
              val: prefs.show_activity_status,
            },
            {
              key: "show_read_receipts" as const,
              label: "Send and receive message read receipts",
              val: prefs.show_read_receipts,
            },
          ].map((item) => (
            <label key={item.key} className="flex items-center justify-between gap-4 cursor-pointer">
              <span className="text-[var(--text-primary)]">{item.label}</span>
              <input
                type="checkbox"
                checked={item.val}
                disabled={saving}
                onChange={(e) => void updatePref({ [item.key]: e.target.checked })}
              />
            </label>
          ))}
        </div>
      </section>

      <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-3">
        <div className="flex items-center gap-2 border-b border-[var(--border)] pb-2.5">
          <Ban className="h-4 w-4 text-rose-500" />
          <h3
            className="text-lg font-normal text-[var(--text-primary)]"
            style={{ fontFamily: "var(--font-display)" }}
          >
            Blocked Accounts
          </h3>
        </div>
        {blockedUsers.length === 0 ? (
          <p className="text-xs text-[var(--text-secondary)]">
            You have not blocked any accounts.
          </p>
        ) : (
          <ul className="space-y-2">
            {blockedUsers.map((bu) => (
              <li
                key={bu.student_id}
                className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] p-3 text-xs"
              >
                <div>
                  <div className="font-semibold text-[var(--text-primary)]">{bu.full_name}</div>
                  {bu.university && (
                    <div className="text-[var(--text-secondary)]">{bu.university}</div>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => void handleUnblock(bu.student_id)}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
                >
                  <UserCheck className="h-3.5 w-3.5" />
                  <span>Unblock</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
