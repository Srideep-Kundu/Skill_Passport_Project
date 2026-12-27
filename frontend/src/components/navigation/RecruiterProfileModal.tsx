import { usePrivateAvatar } from "../../hooks/usePrivateAvatar";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Building2,
  Camera,
  LogOut,
  Settings,
  Trash2,
  User,
  X,
} from "lucide-react";
import { toast } from "sonner";
import {
  ApiError,
  api,
  errorMessage,
  type AuthenticatedUser,
  type RecruiterAnalyticsOverview,
} from "../../api";
import { LanguageSelector } from "../../localization/LanguageSelector";
import {
  getRecruiterInitials,
  RECRUITER_PROFILE_MENU_ITEMS,
  type RecruiterProfileRouteId,
} from "../../navigation/recruiterNavigation";
import { useTheme } from "../../theme/ThemeContext";
import { EditorialButton, LiquidGlassButton } from "../ui/EditorialPrimitives";

interface RecruiterProfileModalProps {
  open: boolean;
  section: RecruiterProfileRouteId;
  token: string;
  email: string;
  role: string;
  userProfile: AuthenticatedUser | null;
  onUserProfileUpdated: (profile: AuthenticatedUser) => void;
  onSelectSection: (section: RecruiterProfileRouteId) => void;
  onClose: () => void;
  onSignOut: () => void;
  signOutLabel: string;
}

const SECTION_ICONS: Record<RecruiterProfileRouteId, typeof User> = {
  recruiter_profile: User,
  recruiter_organization: Building2,
  recruiter_settings: Settings,
};

export function RecruiterProfileModal({
  open,
  section,
  token,
  email,
  role,
  userProfile,
  onUserProfileUpdated,
  onSelectSection,
  onClose,
  onSignOut,
  signOutLabel,
}: RecruiterProfileModalProps) {
  const { isDarkMode, toggleTheme } = useTheme();
  const prefersReduced = useReducedMotion();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [avatarLoadError, setAvatarLoadError] = useState(false);
  const [uploadingAvatar, setUploadingAvatar] = useState(false);
  const [fullNameInput, setFullNameInput] = useState(userProfile?.full_name ?? "");
  const [companyNameInput, setCompanyNameInput] = useState(userProfile?.company_name ?? "");
  const [savingProfile, setSavingProfile] = useState(false);
  const [analytics, setAnalytics] = useState<RecruiterAnalyticsOverview | null>(null);

  const displayName = userProfile?.full_name?.trim() || userProfile?.company_name?.trim() || email;
  const initials = getRecruiterInitials(displayName);
  const privateAvatarUrl = usePrivateAvatar(
    open ? userProfile?.profile_picture_url : null,
    token,
  );
  const resolvedAvatarUrl = !avatarLoadError
    ? privateAvatarUrl
    : null;

  useEffect(() => {
    setAvatarLoadError(false);
  }, [userProfile?.profile_picture_url]);

  useEffect(() => {
    setFullNameInput(userProfile?.full_name ?? "");
    setCompanyNameInput(userProfile?.company_name ?? "");
  }, [userProfile, open]);

  const loadModalData = useCallback(async () => {
    if (!open || !token) return;
    const [nextMe, nextAnalytics] = await Promise.all([
      api.getMe(token).catch(() => null),
      api.getRecruiterAnalytics(token).catch(() => null),
    ]);
    if (nextMe && typeof nextMe === "object" && "email" in nextMe) {
      onUserProfileUpdated(nextMe);
    }
    if (nextAnalytics) {
      setAnalytics(nextAnalytics);
    }
  }, [open, token, onUserProfileUpdated]);

  useEffect(() => {
    void loadModalData();
  }, [loadModalData]);

  useEffect(() => {
    if (!open) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open, onClose]);

  async function handleAvatarChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      setUploadingAvatar(true);
      const updated = await api.uploadAvatar(file, token);
      onUserProfileUpdated(updated);
      toast.success("Profile picture updated.");
    } catch (err) {
      toast.error(errorMessage(err, "Could not update profile picture."));
    } finally {
      setUploadingAvatar(false);
    }
  }

  async function handleRemoveAvatar() {
    try {
      setUploadingAvatar(true);
      const updated = await api.deleteAvatar(token);
      onUserProfileUpdated(updated);
      toast.success("Profile picture removed.");
    } catch (err) {
      toast.error(errorMessage(err, "Could not remove profile picture."));
    } finally {
      setUploadingAvatar(false);
    }
  }

  async function handleSaveProfile(event: React.FormEvent) {
    event.preventDefault();
    const cleanedName = fullNameInput.trim();
    if (!cleanedName) {
      toast.error("Full name is required.");
      return;
    }

    try {
      setSavingProfile(true);
      const updated = await api.updateMe({ full_name: cleanedName }, token);
      onUserProfileUpdated(updated);
      toast.success("Recruiter profile updated.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "Profile could not be updated.");
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleSaveOrganization(event: React.FormEvent) {
    event.preventDefault();
    const cleanedCompany = companyNameInput.trim();
    if (!cleanedCompany) {
      toast.error("Organization name is required.");
      return;
    }

    try {
      setSavingProfile(true);
      const updated = await api.updateMe({ company_name: cleanedCompany }, token);
      onUserProfileUpdated(updated);
      toast.success("Organization details updated.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "Organization could not be updated.");
    } finally {
      setSavingProfile(false);
    }
  }

  if (typeof document === "undefined") return null;

  const activeSectionMeta =
    RECRUITER_PROFILE_MENU_ITEMS.find((item) => item.id === section) ??
    RECRUITER_PROFILE_MENU_ITEMS[0];

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          key="recruiter-profile-modal-backdrop"
          initial={prefersReduced ? { opacity: 1 } : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={prefersReduced ? { opacity: 1 } : { opacity: 0 }}
          transition={{ duration: 0.18, ease: "easeOut" }}
          onClick={onClose}
          className="fixed inset-0 z-[9995] flex items-center justify-center p-3 sm:p-6 bg-black/45"
          style={{ backdropFilter: "blur(4px)", WebkitBackdropFilter: "blur(4px)" }}
        >
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label="Recruiter profile workspace"
            initial={prefersReduced ? { opacity: 1 } : { opacity: 0, scale: 0.97, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={prefersReduced ? { opacity: 1 } : { opacity: 0, scale: 0.97, y: 10 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            onClick={(e) => e.stopPropagation()}
            className="lumina-glass-modal relative w-[95vw] md:w-[75vw] h-[88vh] md:h-[75vh] rounded-2xl overflow-hidden flex flex-col md:flex-row text-[var(--text-primary)] font-sans"
          >
            {/* Top-Right Close Button */}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close profile modal"
              className="absolute top-3.5 right-3.5 z-20 inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)]/80 text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:border-[var(--accent-light)] transition-colors cursor-pointer"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>

            {/* Left Column — 30% */}
            <aside className="w-full md:w-[30%] md:min-w-[235px] md:max-w-[340px] shrink-0 border-b md:border-b-0 md:border-r border-[var(--border)] p-5 sm:p-6 flex flex-col justify-between gap-4 bg-transparent">
              <div className="space-y-5">
                <div className="flex md:flex-col items-center md:items-center gap-4 md:gap-3 text-left md:text-center pt-1">
                  <div className="relative shrink-0">
                    <div
                      className={`h-16 w-16 md:h-20 md:w-20 rounded-full border-2 overflow-hidden flex items-center justify-center text-lg md:text-xl font-bold tracking-wider ${
                        isDarkMode
                          ? "border-[#A66B46] bg-[#100905] text-[#E8E6E3]"
                          : "border-[#955025]/60 bg-[#F7F0E9] text-[#2B1A14]"
                      }`}
                    >
                      {resolvedAvatarUrl ? (
                        <img
                          src={resolvedAvatarUrl}
                          alt={displayName}
                          onError={() => setAvatarLoadError(true)}
                          className="h-full w-full object-cover"
                        />
                      ) : (
                        <span aria-hidden="true">{initials}</span>
                      )}
                    </div>

                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      aria-label="Upload profile picture"
                      onChange={(e) => void handleAvatarChange(e)}
                      className="hidden"
                    />

                    <button
                      type="button"
                      disabled={uploadingAvatar}
                      onClick={() => fileInputRef.current?.click()}
                      aria-label="Change profile picture"
                      title="Change profile picture"
                      className={`absolute -bottom-0.5 -right-0.5 h-7 w-7 rounded-full border flex items-center justify-center transition-colors cursor-pointer disabled:opacity-50 ${
                        isDarkMode
                          ? "border-[#63331C] bg-[#100905] text-[#E8E6E3] hover:bg-[#24150D]"
                          : "border-[#955025]/50 bg-[#FFFFFF] text-[#955025] hover:bg-[#F7F0E9]"
                      }`}
                    >
                      <Camera className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>

                  <div className="min-w-0 flex-1 md:w-full space-y-0.5">
                    <h2
                      className="text-lg font-semibold text-[var(--text-primary)] truncate"
                      title={displayName}
                    >
                      {displayName}
                    </h2>
                    {userProfile?.company_name && (
                      <p className="text-xs font-medium text-[var(--accent-light)] truncate">
                        {userProfile.company_name}
                      </p>
                    )}
                    <p
                      className="text-xs text-[var(--text-secondary)] truncate"
                      title={email}
                    >
                      {email}
                    </p>
                    <div className="pt-1 flex items-center md:justify-center gap-2 flex-wrap">
                      <span className="font-mono text-[10px] uppercase tracking-widest px-2 py-0.5 rounded-full border border-[var(--border)] text-[var(--accent-light)] font-semibold">
                        {role}
                      </span>
                      {resolvedAvatarUrl && (
                        <button
                          type="button"
                          disabled={uploadingAvatar}
                          onClick={() => void handleRemoveAvatar()}
                          className="inline-flex items-center gap-1 text-[11px] text-[var(--text-muted)] hover:text-[var(--error)] transition-colors cursor-pointer"
                          title="Remove profile picture"
                        >
                          <Trash2 className="h-3 w-3" aria-hidden="true" />
                          <span>Remove</span>
                        </button>
                      )}
                    </div>
                  </div>
                </div>

                <nav
                  aria-label="Recruiter profile sections"
                  className="grid grid-cols-2 md:grid-cols-1 gap-1.5 pt-2 border-t border-[var(--border)]"
                >
                  {RECRUITER_PROFILE_MENU_ITEMS.map((item) => {
                    const Icon = SECTION_ICONS[item.id];
                    const isActive = section === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => onSelectSection(item.id)}
                        aria-current={isActive ? "page" : undefined}
                        className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs sm:text-[13px] font-medium text-left transition-colors cursor-pointer border ${
                          isActive
                            ? isDarkMode
                              ? "border-[#A66B46] bg-[#63331C]/35 text-[#E8E6E3] font-semibold"
                              : "border-[#955025] bg-[#955025]/15 text-[#2B1A14] font-semibold"
                            : "border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)]"
                        }`}
                      >
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            isActive ? "text-[var(--accent-light)]" : "text-[var(--text-muted)]"
                          }`}
                          aria-hidden="true"
                        />
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </nav>
              </div>

              <div className="pt-3 border-t border-[var(--border)]">
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onSignOut();
                  }}
                  className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-left transition-colors cursor-pointer ${
                    isDarkMode
                      ? "text-[#F87171] hover:bg-[#F87171]/10"
                      : "text-[#B91C1C] hover:bg-[#B91C1C]/10"
                  }`}
                >
                  <LogOut className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{signOutLabel}</span>
                </button>
              </div>
            </aside>

            {/* Right Column — 70% */}
            <div className="w-full md:w-[70%] flex-1 min-w-0 flex flex-col overflow-hidden">
              <div className="px-5 sm:px-7 py-4 pr-14 border-b border-[var(--border)] shrink-0">
                <div className="font-mono text-[10px] uppercase tracking-widest text-[var(--accent-light)] font-semibold">
                  {activeSectionMeta.category}
                </div>
                <h2
                  className="text-xl sm:text-2xl font-normal text-[var(--text-primary)] mt-0.5"
                  style={{ fontFamily: "var(--font-display)" }}
                >
                  {activeSectionMeta.label}
                </h2>
              </div>

              <div className="flex-1 overflow-y-auto p-5 sm:p-7 space-y-6">
                {/* 1. PROFILE SECTION */}
                {section === "recruiter_profile" && (
                  <form
                    onSubmit={(e) => void handleSaveProfile(e)}
                    className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4"
                  >
                    <div>
                      <h3
                        className="text-lg font-normal text-[var(--text-primary)]"
                        style={{ fontFamily: "var(--font-display)" }}
                      >
                        Recruiter Identity
                      </h3>
                      <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                        Updates to your full name and profile picture reflect immediately in the portal header.
                      </p>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <label className="block space-y-1.5">
                        <span className="font-mono text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                          Full Name
                        </span>
                        <input
                          type="text"
                          required
                          maxLength={200}
                          value={fullNameInput}
                          onChange={(e) => setFullNameInput(e.target.value)}
                          placeholder="Enter recruiter full name"
                          className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--focus-ring)]"
                        />
                      </label>

                      <label className="block space-y-1.5">
                        <span className="font-mono text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                          Work Email
                        </span>
                        <input
                          type="email"
                          disabled
                          value={email}
                          className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-2 text-xs text-[var(--text-muted)] cursor-not-allowed"
                        />
                      </label>
                    </div>

                    <div className="flex justify-end pt-2">
                      <LiquidGlassButton type="submit" disabled={savingProfile} size="sm">
                        {savingProfile ? "Saving..." : "Save Profile"}
                      </LiquidGlassButton>
                    </div>
                  </form>
                )}

                {/* 2. ORGANIZATION SECTION */}
                {section === "recruiter_organization" && (
                  <div className="space-y-6">
                    <form
                      onSubmit={(e) => void handleSaveOrganization(e)}
                      className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4"
                    >
                      <div>
                        <h3
                          className="text-lg font-normal text-[var(--text-primary)]"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          Organization Details
                        </h3>
                        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                          Manage the company name displayed across posted internship opportunities and analytics.
                        </p>
                      </div>

                      <label className="block space-y-1.5">
                        <span className="font-mono text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                          Company / Organization Name
                        </span>
                        <input
                          type="text"
                          required
                          maxLength={255}
                          value={companyNameInput}
                          onChange={(e) => setCompanyNameInput(e.target.value)}
                          className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--focus-ring)]"
                        />
                      </label>

                      <div className="flex justify-end pt-2">
                        <LiquidGlassButton type="submit" disabled={savingProfile} size="sm">
                          {savingProfile ? "Saving..." : "Save Organization"}
                        </LiquidGlassButton>
                      </div>
                    </form>

                    {analytics && (
                      <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4">
                        <h3
                          className="text-lg font-normal text-[var(--text-primary)] border-b border-[var(--border)] pb-2.5"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          Hiring Footprint Summary
                        </h3>
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                          <div className="rounded-xl border border-[var(--border)] p-3">
                            <span className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">
                              Active Postings
                            </span>
                            <div className="mt-1 text-xl font-semibold text-[var(--text-primary)]">
                              {analytics.active_postings}
                            </div>
                          </div>
                          <div className="rounded-xl border border-[var(--border)] p-3">
                            <span className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">
                              Applicants
                            </span>
                            <div className="mt-1 text-xl font-semibold text-[var(--text-primary)]">
                              {analytics.total_applicants}
                            </div>
                          </div>
                          <div className="rounded-xl border border-[var(--border)] p-3">
                            <span className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">
                              Shortlisted
                            </span>
                            <div className="mt-1 text-xl font-semibold text-[var(--text-primary)]">
                              {analytics.shortlisted_candidates}
                            </div>
                          </div>
                          <div className="rounded-xl border border-[var(--border)] p-3">
                            <span className="font-mono text-[10px] uppercase text-[var(--text-secondary)]">
                              Offers Extended
                            </span>
                            <div className="mt-1 text-xl font-semibold text-[var(--text-primary)]">
                              {analytics.offers_extended}
                            </div>
                          </div>
                        </div>
                      </section>
                    )}
                  </div>
                )}

                {/* 3. SETTINGS SECTION */}
                {section === "recruiter_settings" && (
                  <div className="space-y-6">
                    <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-3">
                      <div>
                        <h3
                          className="text-lg font-normal text-[var(--text-primary)]"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          Language
                        </h3>
                        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                          Choose your preferred interface language across the recruiter portal.
                        </p>
                      </div>
                      <LanguageSelector />
                    </section>

                    <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4">
                      <h3
                        className="text-lg font-normal text-[var(--text-primary)] border-b border-[var(--border)] pb-3"
                        style={{ fontFamily: "var(--font-display)" }}
                      >
                        Display Preferences
                      </h3>
                      <div className="flex items-center justify-between gap-4">
                        <div>
                          <div className="text-sm font-medium text-[var(--text-primary)]">
                            Theme Mode
                          </div>
                          <div className="text-xs text-[var(--text-secondary)]">
                            Currently using {isDarkMode ? "Dark Mode" : "Light Mode"}.
                          </div>
                        </div>
                        <EditorialButton variant="secondary" onClick={toggleTheme}>
                          Switch to {isDarkMode ? "Light" : "Dark"} Mode
                        </EditorialButton>
                      </div>
                    </section>
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}
