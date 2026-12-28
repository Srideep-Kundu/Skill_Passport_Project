import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Award,
  Camera,
  CheckCircle2,
  FileText,
  LogOut,
  Plus,
  Settings,
  ShieldCheck,
  Trash2,
  User,
  X,
} from "lucide-react";
import { toast } from "sonner";
import {
  ApiError,
  api,
  errorMessage,
  resolveApiAssetUrl,
  type AuthenticatedUser,
  type CandidateProfile,
  type Passport,
  type StudentAchievement,
} from "../../api";
import { LanguageSelector } from "../../localization/LanguageSelector";
import {
  getStudentInitials,
  STUDENT_PROFILE_MENU_ITEMS,
  type StudentProfileRouteId,
} from "../../navigation/studentNavigation";
import { useTheme } from "../../theme/ThemeContext";
import { AutomationPreferences } from "../AutomationPreferences";
import { DigiLockerVerification } from "../DigiLockerVerification";
import { SocialPrivacySettingsPanel } from "../social/SocialPrivacySettingsPanel";
import { LightAppearanceSettings } from "../LightAppearanceSettings";
import { SkillBadge } from "../SkillBadge";
import { EditorialButton, LiquidGlassButton } from "../ui/EditorialPrimitives";
import { SecondaryNavigationBar } from "./SecondaryNavigationBar";
import { useSlidingNav } from "./useSlidingNav";

const ResumeIntelligence = lazy(async () => ({
  default: (await import("../ResumeIntelligence")).ResumeIntelligence,
}));
const LinkedInIntelligence = lazy(async () => ({
  default: (await import("../LinkedInIntelligence")).LinkedInIntelligence,
}));
const GitHubVerification = lazy(async () => ({
  default: (await import("../../pages/GitHubVerification")).GitHubVerification,
}));

interface StudentProfileModalProps {
  open: boolean;
  section: StudentProfileRouteId;
  token: string;
  email: string;
  role: string;
  userProfile: AuthenticatedUser | null;
  onUserProfileUpdated: (profile: AuthenticatedUser) => void;
  onSelectSection: (section: StudentProfileRouteId) => void;
  onClose: () => void;
  onSignOut: () => void;
  signOutLabel: string;
  onDataChanged?: () => void;
}

type EvidenceSubTab = "resume" | "linkedin" | "digilocker" | "github";

const EVIDENCE_SUB_TABS: readonly { id: EvidenceSubTab; label: string }[] = [
  { id: "resume", label: "Resume" },
  { id: "linkedin", label: "LinkedIn" },
  { id: "digilocker", label: "DigiLocker" },
  { id: "github", label: "GitHub" },
];

const SECTION_ICONS: Record<StudentProfileRouteId, typeof User> = {
  profile_overview: User,
  profile_evidence: FileText,
  profile_badging: Award,
  profile_settings: Settings,
};

export function StudentProfileModal({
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
  onDataChanged,
}: StudentProfileModalProps) {
  const { isDarkMode, toggleTheme } = useTheme();
  const prefersReduced = useReducedMotion();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { navRef: profileNavRef, sliderRef: profileSliderRef } = useSlidingNav(
    section,
    open && !isDarkMode,
    "profile-modal-sections"
  );

  const [avatarLoadError, setAvatarLoadError] = useState(false);
  const [uploadingAvatar, setUploadingAvatar] = useState(false);

  // Profile edit form state
  const [fullNameInput, setFullNameInput] = useState("");
  const [universityInput, setUniversityInput] = useState("");
  const [graduationYearInput, setGraduationYearInput] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);

  // Shared student data loaded inside modal
  const [passport, setPassport] = useState<Passport | null>(null);
  const [candidateProfile, setCandidateProfile] = useState<CandidateProfile | null>(null);
  const [recruiterConsent, setRecruiterConsent] = useState<boolean>(false);
  const [togglingConsent, setTogglingConsent] = useState(false);
  const [evidenceTab, setEvidenceTab] = useState<EvidenceSubTab>("resume");

  // Badging & Achievements state
  const [achievements, setAchievements] = useState<StudentAchievement[]>([]);
  const [loadingBadges, setLoadingBadges] = useState(false);
  const [showAddAchievement, setShowAddAchievement] = useState(false);
  const [achTitle, setAchTitle] = useState("");
  const [achType, setAchType] = useState("hackathon");
  const [achIssuer, setAchIssuer] = useState("");
  const [achDate, setAchDate] = useState("");
  const [achDescription, setAchDescription] = useState("");
  const [achProofUrl, setAchProofUrl] = useState("");
  const [savingAchievement, setSavingAchievement] = useState(false);

  const displayName = userProfile?.full_name?.trim() || email;
  const initials = getStudentInitials(userProfile?.full_name?.trim() || email);
  const resolvedAvatarUrl = !avatarLoadError ? resolveApiAssetUrl(userProfile?.profile_picture_url) : null;

  useEffect(() => {
    setAvatarLoadError(false);
  }, [userProfile?.profile_picture_url]);

  useEffect(() => {
    if (!open || section !== "profile_evidence") {
      setEvidenceTab("resume");
    }
  }, [open, section]);

  useEffect(() => {
    setFullNameInput(userProfile?.full_name ?? "");
    setUniversityInput(userProfile?.university ?? "");
    setGraduationYearInput(userProfile?.graduation_year ? String(userProfile.graduation_year) : "");
  }, [userProfile, open]);

  const loadModalData = useCallback(async () => {
    if (!open || !token) return;
    try {
      setLoadingBadges(true);
      const [nextMe, nextPassport, nextProfile, nextConsent, nextAchievements] = await Promise.all([
        api.getMe(token).catch(() => null),
        api.passport(token).catch(() => null),
        api.candidateProfile(token).catch(() => null),
        api.recruiterEvidenceConsent(token).catch(() => ({ recruiter_evidence_consent: false })),
        api.getStudentAchievements(token).catch(() => []),
      ]);
      if (nextMe && typeof nextMe === "object" && "email" in nextMe) {
        onUserProfileUpdated(nextMe);
      }
      if (nextPassport) setPassport(nextPassport);
      if (nextProfile) setCandidateProfile(nextProfile);
      setRecruiterConsent(Boolean(nextConsent?.recruiter_evidence_consent));
      setAchievements(Array.isArray(nextAchievements) ? nextAchievements : []);
    } finally {
      setLoadingBadges(false);
    }
  }, [open, token, onUserProfileUpdated]);

  useEffect(() => {
    void loadModalData();
  }, [loadModalData]);

  // Escape key & body scroll lock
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
    const parsedYear = graduationYearInput.trim() ? Number(graduationYearInput.trim()) : null;
    if (parsedYear !== null && (Number.isNaN(parsedYear) || parsedYear < 2000 || parsedYear > 2100)) {
      toast.error("Graduation year must be between 2000 and 2100.");
      return;
    }

    try {
      setSavingProfile(true);
      const updated = await api.updateMe(
        {
          full_name: cleanedName,
          university: universityInput.trim() || null,
          graduation_year: parsedYear,
        },
        token
      );
      onUserProfileUpdated(updated);
      toast.success("Profile updated.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "Profile could not be updated.");
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleToggleConsent() {
    try {
      setTogglingConsent(true);
      const next = await api.setRecruiterEvidenceConsent(!recruiterConsent, token);
      setRecruiterConsent(next.recruiter_evidence_consent);
      onDataChanged?.();
      toast.success(
        next.recruiter_evidence_consent
          ? "Recruiter evidence access enabled."
          : "Recruiter evidence access restricted."
      );
    } catch (err) {
      toast.error(errorMessage(err, "Could not update evidence consent."));
    } finally {
      setTogglingConsent(false);
    }
  }

  async function handleAddAchievement(event: React.FormEvent) {
    event.preventDefault();
    if (!achTitle.trim() || !achIssuer.trim() || !achDescription.trim()) {
      toast.error("Title, organization, and description are required.");
      return;
    }
    try {
      setSavingAchievement(true);
      const created = await api.addStudentAchievement(
        {
          title: achTitle.trim(),
          achievement_type: achType,
          issuer_organization: achIssuer.trim(),
          issue_date: achDate ? new Date(achDate).toISOString() : new Date().toISOString(),
          description: achDescription.trim(),
          proof_url: achProofUrl.trim() || undefined,
        },
        token
      );
      setAchievements((prev) => [created, ...prev]);
      setShowAddAchievement(false);
      setAchTitle("");
      setAchIssuer("");
      setAchDate("");
      setAchDescription("");
      setAchProofUrl("");
      onDataChanged?.();
      toast.success("Achievement added to your passport.");
    } catch (err) {
      toast.error(errorMessage(err, "Could not save achievement."));
    } finally {
      setSavingAchievement(false);
    }
  }

  function handleEvidenceMutated() {
    void loadModalData();
    onDataChanged?.();
  }

  if (typeof document === "undefined") return null;

  const skills = passport?.skills ?? [];
  const verifiedSkills = skills.filter((s) => s.verification_tier === "verified");
  const partialSkills = skills.filter((s) => s.verification_tier === "partially_verified");
  const unverifiedSkills = skills.filter((s) => s.verification_tier === "unverified");

  const completeness = candidateProfile?.profile_completeness;
  const completenessChecks = [
    { label: "Active Resume", ok: !!completeness?.has_active_resume },
    { label: "Project Evidence", ok: !!completeness?.has_project_evidence },
    { label: "Verified Evidence", ok: !!completeness?.has_verified_evidence },
    { label: "Evidence-Backed Skills", ok: !!completeness?.has_evidence_backed_skills },
    { label: "GitHub Linked", ok: !!completeness?.has_github_identity },
  ];

  const activeSectionMeta =
    STUDENT_PROFILE_MENU_ITEMS.find((item) => item.id === section) ?? STUDENT_PROFILE_MENU_ITEMS[0];

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          key="student-profile-modal-backdrop"
          initial={prefersReduced ? { opacity: 1 } : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={prefersReduced ? { opacity: 1 } : { opacity: 0 }}
          transition={{ duration: 0.18, ease: "easeOut" }}
          onClick={onClose}
          className={`fixed inset-0 z-[9995] flex items-center justify-center p-3 sm:p-6 ${
            isDarkMode ? "bg-black/45" : "porcelain-modal-backdrop"
          }`}
          style={
            isDarkMode
              ? { backdropFilter: "blur(4px)", WebkitBackdropFilter: "blur(4px)" }
              : undefined
          }
        >
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label="Student profile workspace"
            initial={prefersReduced ? { opacity: 1 } : { opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={prefersReduced ? { opacity: 1 } : { opacity: 0, scale: 0.96, y: 8 }}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
            onClick={(e) => e.stopPropagation()}
            className={`lumina-glass-modal relative overflow-hidden flex flex-col md:flex-row text-[var(--text-primary)] font-sans ${
              isDarkMode
                ? "w-[95vw] md:w-[75vw] h-[88vh] md:h-[75vh] rounded-2xl"
                : "porcelain-profile-modal"
            }`}
          >
            {/* Top-Right Close Button */}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close profile modal"
              className={`absolute z-20 inline-flex items-center justify-center cursor-pointer ${
                isDarkMode
                  ? "top-3.5 right-3.5 h-8 w-8 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)]/80 text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:border-[var(--accent-light)] transition-colors"
                  : "porcelain-close-btn top-5 right-6"
              }`}
            >
              <X className={isDarkMode ? "h-4 w-4" : "h-5 w-5"} aria-hidden="true" />
            </button>

            {/* Left Column — 30% (Fixed) */}
            <aside
              className={`w-full md:w-[30%] md:min-w-[235px] md:max-w-[340px] shrink-0 border-b md:border-b-0 md:border-r p-5 sm:p-7 flex flex-col justify-between gap-4 ${
                isDarkMode ? "border-[var(--border)] bg-transparent" : "porcelain-sidebar"
              }`}
            >
              <div className="space-y-6">
                {/* Avatar + Identity */}
                <div className="flex md:flex-col items-center gap-4 md:gap-3 text-left md:text-center pt-1">
                  <div className="relative shrink-0">
                    <div
                      className={`overflow-hidden flex items-center justify-center tracking-wider ${
                        isDarkMode
                          ? "h-16 w-16 md:h-20 md:w-20 rounded-full border-2 border-[#A66B46] bg-[#100905] text-[#E8E6E3] text-lg md:text-xl font-bold"
                          : "porcelain-avatar"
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
                      className={`absolute -bottom-0.5 -right-0.5 flex items-center justify-center cursor-pointer disabled:opacity-50 ${
                        isDarkMode
                          ? "h-7 w-7 rounded-full border border-[#63331C] bg-[#100905] text-[#E8E6E3] hover:bg-[#24150D] transition-colors"
                          : "porcelain-camera-btn"
                      }`}
                    >
                      <Camera className={isDarkMode ? "h-3.5 w-3.5" : "h-4 w-4"} aria-hidden="true" />
                    </button>
                  </div>

                  <div className="min-w-0 flex-1 md:w-full space-y-1">
                    <h2
                      className={`text-lg md:text-[21px] truncate ${
                        isDarkMode ? "font-semibold text-[var(--text-primary)]" : "font-medium text-[#171917]"
                      }`}
                      title={displayName}
                    >
                      {displayName}
                    </h2>
                    <p
                      className={`text-xs truncate ${
                        isDarkMode ? "text-[var(--text-secondary)]" : "text-[#4B5756]"
                      }`}
                      title={email}
                    >
                      {email}
                    </p>
                    <div className="pt-1.5 flex items-center md:justify-center gap-2 flex-wrap">
                      <span
                        className={
                          isDarkMode
                            ? "font-mono text-[10px] uppercase tracking-widest px-2 py-0.5 rounded-full border border-[var(--border)] text-[var(--accent-light)] font-semibold"
                            : "porcelain-role-badge uppercase"
                        }
                      >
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

                {/* Vertical Section Navigation (with sliding black pill in Light Mode) */}
                <nav
                  ref={isDarkMode ? undefined : profileNavRef}
                  aria-label="Profile modal sections"
                  className={`grid grid-cols-2 md:grid-cols-1 gap-1.5 pt-4 border-t ${
                    isDarkMode ? "border-[var(--border)]" : "porcelain-nav border-[#DFE8E5]"
                  }`}
                >
                  {!isDarkMode && (
                    <span ref={profileSliderRef} className="porcelain-nav-slider" aria-hidden="true" />
                  )}
                  {STUDENT_PROFILE_MENU_ITEMS.map((item) => {
                    const Icon = SECTION_ICONS[item.id];
                    const isActive = section === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => onSelectSection(item.id)}
                        aria-current={isActive ? "page" : undefined}
                        className={
                          isDarkMode
                            ? `w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs sm:text-[13px] font-medium text-left transition-colors cursor-pointer border ${
                                isActive
                                  ? "border-[#A66B46] bg-[#63331C]/35 text-[#E8E6E3] font-semibold"
                                  : "border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)]"
                              }`
                            : "w-full flex items-center gap-3 text-left cursor-pointer"
                        }
                      >
                        <Icon
                          className={`h-[18px] w-[18px] shrink-0 ${
                            isDarkMode
                              ? isActive
                                ? "text-[var(--accent-light)]"
                                : "text-[var(--text-muted)]"
                              : ""
                          }`}
                          aria-hidden="true"
                        />
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </nav>
              </div>

              {/* Separate Sign Out at Bottom */}
              <div className={`pt-4 border-t ${isDarkMode ? "border-[var(--border)]" : "border-[#DFE8E5]"}`}>
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onSignOut();
                  }}
                  className={
                    isDarkMode
                      ? "w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-left transition-colors cursor-pointer text-[#F87171] hover:bg-[#F87171]/10"
                      : "porcelain-signout-btn w-full flex items-center gap-3 text-[14px] font-medium text-left cursor-pointer"
                  }
                >
                  <LogOut className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
                  <span>{signOutLabel}</span>
                </button>
              </div>
            </aside>

            {/* Right Column — 70% (Independently Scrollable) */}
            <div className="w-full md:w-[70%] flex-1 min-w-0 flex flex-col overflow-hidden">
              <div
                className={`px-6 sm:px-9 py-5 pr-20 shrink-0 ${
                  isDarkMode ? "border-b border-[var(--border)]" : "porcelain-panel-header"
                }`}
              >
                <div
                  className={`font-mono text-[10.5px] uppercase font-semibold ${
                    isDarkMode ? "tracking-widest text-[var(--accent-light)]" : "porcelain-panel-eyebrow"
                  }`}
                >
                  {activeSectionMeta.category}
                </div>
                <h2
                  className={
                    isDarkMode
                      ? "text-xl sm:text-2xl font-normal text-[var(--text-primary)] mt-0.5"
                      : "porcelain-panel-title mt-1"
                  }
                  style={{ fontFamily: "var(--font-display)" }}
                >
                  {activeSectionMeta.label}
                </h2>
              </div>

              {section === "profile_evidence" && (
                <div className="shrink-0 pt-2">
                  <SecondaryNavigationBar
                    tabs={EVIDENCE_SUB_TABS}
                    activeTabId={evidenceTab}
                    onSelect={(id) => setEvidenceTab(id as EvidenceSubTab)}
                    isDarkMode={isDarkMode}
                    ariaLabel="Evidence secondary navigation"
                    layoutGroupId="evidence-secondary-tab-underline"
                    embedded
                  />
                </div>
              )}

              <div className={`flex-1 overflow-y-auto p-6 sm:p-9 space-y-6 ${isDarkMode ? "" : "porcelain-scroll"}`}>
                <motion.div
                  key={section}
                  initial={prefersReduced ? false : { opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.2, ease: "easeOut" }}
                  className="space-y-6"
                >
                {/* 1. PROFILE SECTION */}
                {section === "profile_overview" && (
                  <div className="space-y-6">
                    <form
                      onSubmit={(e) => void handleSaveProfile(e)}
                      className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4"
                    >
                      <div>
                        <h3
                          className="text-lg font-normal text-[var(--text-primary)]"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          Personal & Academic Information
                        </h3>
                        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                          Updates to your full name and profile picture reflect immediately across your account navigation.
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
                            className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--focus-ring)]"
                          />
                        </label>

                        <label className="block space-y-1.5">
                          <span className="font-mono text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                            Email Address
                          </span>
                          <input
                            type="email"
                            disabled
                            value={email}
                            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-2 text-xs text-[var(--text-muted)] cursor-not-allowed"
                          />
                        </label>

                        <label className="block space-y-1.5">
                          <span className="font-mono text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                            University / Institution
                          </span>
                          <input
                            type="text"
                            maxLength={255}
                            value={universityInput}
                            onChange={(e) => setUniversityInput(e.target.value)}
                            placeholder="Optional"
                            className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--focus-ring)]"
                          />
                        </label>

                        <label className="block space-y-1.5">
                          <span className="font-mono text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                            Graduation Year
                          </span>
                          <input
                            type="number"
                            min={2000}
                            max={2100}
                            value={graduationYearInput}
                            onChange={(e) => setGraduationYearInput(e.target.value)}
                            placeholder="e.g. 2027"
                            className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--focus-ring)]"
                          />
                        </label>
                      </div>

                      <div className="flex justify-end pt-2">
                        <LiquidGlassButton type="submit" size="sm" disabled={savingProfile}>
                          {savingProfile ? "Saving..." : "Save Profile"}
                        </LiquidGlassButton>
                      </div>
                    </form>

                    {/* Existing Profile Completeness & Connected Sources */}
                    <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4">
                      <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
                        <h3
                          className="text-lg font-normal text-[var(--text-primary)]"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          Passport Readiness & Linked Sources
                        </h3>
                        <span className="font-mono text-xs text-[var(--accent-light)] font-semibold">
                          {completenessChecks.filter((c) => c.ok).length} / {completenessChecks.length} Complete
                        </span>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                        {completenessChecks.map((check) => (
                          <div
                            key={check.label}
                            className="flex items-center justify-between rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                          >
                            <span className="text-[var(--text-primary)]">{check.label}</span>
                            <span
                              className={`font-mono text-[11px] font-semibold ${
                                check.ok ? "text-[var(--success)]" : "text-[var(--text-muted)]"
                              }`}
                            >
                              {check.ok ? "Linked" : "Pending"}
                            </span>
                          </div>
                        ))}
                      </div>

                      <div className="flex flex-wrap gap-2 pt-1 font-mono text-xs text-[var(--text-secondary)]">
                        {candidateProfile?.active_resume && (
                          <span className="border border-[var(--border)] px-3 py-1 rounded-full">
                            Active Resume: {candidateProfile.active_resume.original_filename}
                          </span>
                        )}
                        {candidateProfile?.active_linkedin_import && (
                          <span className="border border-[var(--border)] px-3 py-1 rounded-full">
                            LinkedIn: {candidateProfile.active_linkedin_import.original_filename}
                          </span>
                        )}
                        {userProfile?.github_username && (
                          <span className="border border-[var(--border)] px-3 py-1 rounded-full">
                            GitHub: @{userProfile.github_username}
                          </span>
                        )}
                      </div>
                    </section>
                  </div>
                )}

                {/* 2. EVIDENCE SECTION (DARK MODE) */}
                {section === "profile_evidence" && (
                  <Suspense
                    fallback={
                      <div className="py-12 text-center font-mono text-xs text-[var(--text-muted)]">
                        Loading evidence workspace...
                      </div>
                    }
                  >
                    <div>
                      {evidenceTab === "resume" && (
                        <ResumeIntelligence token={token} onChanged={handleEvidenceMutated} />
                      )}
                      {evidenceTab === "linkedin" && (
                        <LinkedInIntelligence token={token} onChanged={handleEvidenceMutated} />
                      )}
                      {evidenceTab === "digilocker" && (
                        <DigiLockerVerification token={token} onEvidenceImported={handleEvidenceMutated} />
                      )}
                      {evidenceTab === "github" && (
                        <GitHubVerification
                          token={token}
                          evidence={passport?.evidence ?? []}
                          onVerified={handleEvidenceMutated}
                        />
                      )}
                    </div>
                  </Suspense>
                )}

                {/* 3. BADGING SECTION (DARK MODE) */}
                {section === "profile_badging" && (
                  <div className="space-y-6">
                    {/* Verified Skill Badges */}
                    <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4">
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-3">
                        <div>
                          <h3
                            className="text-lg font-normal text-[var(--text-primary)]"
                            style={{ fontFamily: "var(--font-display)" }}
                          >
                            Skill Verification Badges
                          </h3>
                          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                            Every badge reflects persisted skill evidence and verification tier.
                          </p>
                        </div>
                        <div className="flex items-center gap-2 font-mono text-[11px]">
                          <span className="text-[var(--success)]">{verifiedSkills.length} Verified</span>
                          <span className="text-[var(--text-muted)]">·</span>
                          <span className="text-[var(--warning)]">{partialSkills.length} Partial</span>
                          <span className="text-[var(--text-muted)]">·</span>
                          <span className="text-[var(--text-muted)]">{unverifiedSkills.length} Unverified</span>
                        </div>
                      </div>

                      {loadingBadges && !passport ? (
                        <p className="font-mono text-xs text-[var(--text-muted)] py-4">Loading badges...</p>
                      ) : skills.length > 0 ? (
                        <div className="flex flex-wrap gap-2">
                          {skills.map((skill) => (
                            <SkillBadge
                              key={skill.id}
                              name={skill.canonical_name}
                              tier={skill.verification_tier}
                            />
                          ))}
                        </div>
                      ) : (
                        <p className="text-xs text-[var(--text-secondary)]">
                          No skill badges earned yet. Submit project, resume, or certification evidence to generate verified badges.
                        </p>
                      )}
                    </section>

                    {/* Student Achievements & Awards */}
                    <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4">
                      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
                        <div>
                          <h3
                            className="text-lg font-normal text-[var(--text-primary)]"
                            style={{ fontFamily: "var(--font-display)" }}
                          >
                            Achievements & Credentials
                          </h3>
                          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                            Hackathons, competitions, publications, and verified awards linked to your passport.
                          </p>
                        </div>
                        <EditorialButton
                          variant="primary"
                          onClick={() => setShowAddAchievement((prev) => !prev)}
                        >
                          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>{showAddAchievement ? "Cancel" : "Add Achievement"}</span>
                        </EditorialButton>
                      </div>

                      {showAddAchievement && (
                        <form
                          onSubmit={(e) => void handleAddAchievement(e)}
                          className="border border-[var(--border)] rounded-xl p-4 space-y-3"
                        >
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            <input
                              type="text"
                              required
                              placeholder="Achievement title"
                              value={achTitle}
                              onChange={(e) => setAchTitle(e.target.value)}
                              className="rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)]"
                            />
                            <select
                              value={achType}
                              onChange={(e) => setAchType(e.target.value)}
                              aria-label="Achievement type"
                              className="rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)]"
                            >
                              <option value="hackathon">Hackathon</option>
                              <option value="competition">Competition</option>
                              <option value="award">Award</option>
                              <option value="publication">Publication</option>
                              <option value="leadership">Leadership</option>
                              <option value="extracurricular">Extracurricular</option>
                            </select>
                            <input
                              type="text"
                              required
                              placeholder="Issuing organization"
                              value={achIssuer}
                              onChange={(e) => setAchIssuer(e.target.value)}
                              className="rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)]"
                            />
                            <input
                              type="date"
                              aria-label="Issue date"
                              value={achDate}
                              onChange={(e) => setAchDate(e.target.value)}
                              className="rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)]"
                            />
                          </div>
                          <input
                            type="url"
                            placeholder="Proof URL (optional)"
                            value={achProofUrl}
                            onChange={(e) => setAchProofUrl(e.target.value)}
                            className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)]"
                          />
                          <textarea
                            required
                            rows={2}
                            placeholder="Description of outcome or recognition"
                            value={achDescription}
                            onChange={(e) => setAchDescription(e.target.value)}
                            className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-background)] px-3 py-2 text-xs text-[var(--text-primary)]"
                          />
                          <div className="flex justify-end">
                            <LiquidGlassButton type="submit" size="sm" disabled={savingAchievement}>
                              {savingAchievement ? "Saving..." : "Save Achievement"}
                            </LiquidGlassButton>
                          </div>
                        </form>
                      )}

                      {achievements.length > 0 ? (
                        <ul className="space-y-2.5">
                          {achievements.map((ach) => (
                            <li
                              key={ach.id}
                              className="border border-[var(--border)] rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                            >
                              <div className="space-y-1">
                                <div className="flex items-center gap-2 flex-wrap">
                                  <span className="text-sm font-semibold text-[var(--text-primary)]">
                                    {ach.title}
                                  </span>
                                  <span className="font-mono text-[10px] uppercase border border-[var(--border)] px-2 py-0.5 rounded-full text-[var(--accent-light)]">
                                    {ach.achievement_type}
                                  </span>
                                </div>
                                <p className="text-xs text-[var(--text-secondary)]">
                                  {ach.issuer_organization} · {new Date(ach.issue_date).toLocaleDateString()}
                                </p>
                                <p className="text-xs text-[var(--text-secondary)]">{ach.description}</p>
                              </div>
                              <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[var(--success)] shrink-0">
                                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                                <span>{ach.verification_status.replaceAll("_", " ")}</span>
                              </span>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-xs text-[var(--text-secondary)]">
                          No achievements recorded yet.
                        </p>
                      )}
                    </section>
                  </div>
                )}

                {/* 4. SETTINGS SECTION (DARK MODE) */}
                {section === "profile_settings" && (
                  <div className="space-y-6">
                    {/* Language Preference */}
                    <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-3">
                      <div>
                        <h3
                          className="text-lg font-normal text-[var(--text-primary)]"
                          style={{ fontFamily: "var(--font-display)" }}
                        >
                          Language
                        </h3>
                        <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                          Choose your preferred interface language across the student portal.
                        </p>
                      </div>
                      <LanguageSelector />
                    </section>

                    {/* Appearance & Privacy */}
                    <section className="border border-[var(--border)] bg-[var(--surface)] rounded-[12px] p-5 sm:p-6 space-y-4">
                      <h3
                        className="text-lg font-normal text-[var(--text-primary)] border-b border-[var(--border)] pb-3"
                        style={{ fontFamily: "var(--font-display)" }}
                      >
                        Display & Evidence Privacy
                      </h3>

                      <div className="flex items-center justify-between gap-4">
                        <div>
                          <div className="text-sm font-medium text-[var(--text-primary)]">Theme Mode</div>
                          <div className="text-xs text-[var(--text-secondary)]">
                            Currently using {isDarkMode ? "Dark Mode" : "Light Mode"}.
                          </div>
                        </div>
                        <EditorialButton variant="secondary" onClick={toggleTheme}>
                          Switch to {isDarkMode ? "Light" : "Dark"} Mode
                        </EditorialButton>
                      </div>

                      <LightAppearanceSettings />

                      <div className="flex items-center justify-between gap-4 pt-3 border-t border-[var(--border)]">
                        <div>
                          <div className="text-sm font-medium text-[var(--text-primary)]">
                            Recruiter Raw Evidence Consent
                          </div>
                          <div className="text-xs text-[var(--text-secondary)]">
                            Allow matched recruiters to view your raw uploaded evidence items.
                          </div>
                        </div>
                        <button
                          type="button"
                          disabled={togglingConsent}
                          onClick={() => void handleToggleConsent()}
                          className={`inline-flex items-center gap-2 rounded-full px-4 py-1.5 font-mono text-xs border transition-colors cursor-pointer disabled:opacity-50 ${
                            recruiterConsent
                              ? "border-[var(--success)]/40 bg-[var(--success-bg)] text-[var(--success)] font-semibold"
                              : "border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                          }`}
                        >
                          <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>{recruiterConsent ? "Shared" : "Restricted"}</span>
                        </button>
                      </div>
                    </section>

                    {/* Existing Automation Preferences */}
                    <AutomationPreferences token={token} />

                    {/* Social Privacy, Discoverability & Blocked Accounts */}
                    <SocialPrivacySettingsPanel token={token} />
                  </div>
                )}
                </motion.div>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}
