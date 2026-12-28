import { useEffect, useState } from "react";
import { ArrowRight, LogIn, UserPlus, GraduationCap, Briefcase, BookOpen, Building2, X, ArrowLeft } from "lucide-react";
import { GoogleLogin } from "@react-oauth/google";
import { toast } from "sonner";
import { ApiError, api } from "../api";
import type { ForgotPasswordResponse } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { useTheme } from "../theme/ThemeContext";
import { getBrandLogoSrc } from "../components/BrandLogo";
import { ThemeToggle } from "../components/ThemeToggle";
import { LiquidEmberCanvas } from "../components/ui/LiquidEmberCanvas";

type Mode = "login" | "register" | "forgot_password" | "reset_password";
type RegistrationRole = "student" | "recruiter" | "academician" | "institution";

interface AuthPageLightProps {
  isModal?: boolean;
  initialMode?: Mode;
  initialRole?: RegistrationRole;
  initialResetToken?: string;
  onClose?: () => void;
  onBusyChange?: (busy: boolean) => void;
}

const DEMO_ACCOUNTS = [
  { label: "Student", sub: "Maya Rivera", email: "maya@example.demo" },
  { label: "Recruiter", sub: "Arjun Mehta · TechNova", email: "recruiter.demo@technova.com" },
  { label: "Faculty", sub: "Dr. Ananya Sharma", email: "faculty.demo@example.com" },
  { label: "Institution", sub: "Dr. Vikram Rao", email: "institution.demo@example.com" },
] as const;

const ROLE_OPTIONS: { id: RegistrationRole; label: string; orgLabel: string; orgPlaceholder: string }[] = [
  { id: "student", label: "Student", orgLabel: "University (optional)", orgPlaceholder: "University" },
  { id: "recruiter", label: "Recruiter", orgLabel: "Company name", orgPlaceholder: "TechNova Labs" },
  { id: "academician", label: "Faculty", orgLabel: "Institution name", orgPlaceholder: "NIT University" },
  { id: "institution", label: "Institution", orgLabel: "Institution name", orgPlaceholder: "NIT University" },
];

function RoleGlyph({ role }: { role: RegistrationRole }) {
  if (role === "student") return <GraduationCap className="h-4 w-4 shrink-0" />;
  if (role === "recruiter") return <Briefcase className="h-4 w-4 shrink-0" />;
  if (role === "academician") return <BookOpen className="h-4 w-4 shrink-0" />;
  return <Building2 className="h-4 w-4 shrink-0" />;
}

export function AuthPageLight({
  isModal = false,
  initialMode = "login",
  initialRole = "student",
  initialResetToken = "",
  onClose,
  onBusyChange,
}: AuthPageLightProps) {
  const { setSession } = useAuth();
  const { isDarkMode } = useTheme();
  const [mode, setMode] = useState<Mode>(initialMode);
  const [role, setRole] = useState<RegistrationRole>(initialRole);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    onBusyChange?.(busy);
  }, [busy, onBusyChange]);

  // Handle GitHub OAuth callback exchange (shared across both themes)
  useEffect(() => {
    try {
      const params = new URLSearchParams(window.location.search);
      const ghCode = params.get("code");
      const ghState = params.get("state");
      if (!ghCode) return;

      let targetRole: RegistrationRole = "student";
      if (ghState?.startsWith("recruiter:")) {
        targetRole = "recruiter";
      } else if (ghState?.startsWith("academician:")) {
        targetRole = "academician";
      } else if (ghState?.startsWith("institution:")) {
        targetRole = "institution";
      }
      const roleLabel =
        targetRole === "recruiter"
          ? "Recruiter"
          : targetRole === "academician"
          ? "Faculty"
          : targetRole === "institution"
          ? "Institution"
          : "Student";

      window.history.replaceState({}, document.title, window.location.pathname);
      setBusy(true);
      api
        .exchangeGitHubCode({ code: ghCode, role: targetRole })
        .then((session) => {
          setSession(session, "GitHub User");
          toast.success(`Signed in successfully with GitHub as ${roleLabel}.`);
          onClose?.();
        })
        .catch((caught) => {
          const msg =
            caught instanceof ApiError
              ? caught.detail
              : "GitHub sign-in failed. Please try again.";
          setError(msg);
          toast.error(msg);
        })
        .finally(() => {
          setBusy(false);
        });
    } catch {
      // Ignore URL parsing errors
    }
  }, [onClose, setSession]);

  // Sign in state
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [showLoginPwd, setShowLoginPwd] = useState(false);

  // Sign up state
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [signupEmail, setSignupEmail] = useState("");
  const [signupPassword, setSignupPassword] = useState("");
  const [showSignupPwd, setShowSignupPwd] = useState(false);

  // Password reset state
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotResp, setForgotResp] = useState<ForgotPasswordResponse | null>(null);
  const [resetToken, setResetToken] = useState(initialResetToken);
  const [newPassword, setNewPassword] = useState("");

  const activeRoleMeta = ROLE_OPTIONS.find((r) => r.id === role) ?? ROLE_OPTIONS[0];
  const panelDataMode = mode === "register" ? "signup" : "signin";

  async function submitLogin(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const session = await api.login({ email: loginEmail.trim(), password: loginPassword });
      setSession(session, loginEmail.trim());
      toast.success("Signed in successfully.");
      onClose?.();
    } catch (caught) {
      const msg = caught instanceof ApiError ? caught.detail : "Invalid credentials. Please try again.";
      setError(msg);
      toast.error(msg);
    } finally {
      setBusy(false);
    }
  }

  async function submitSignup(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (role === "student") {
        const session = await api.registerStudent({
          email: signupEmail.trim(),
          password: signupPassword,
          full_name: fullName.trim(),
          university: orgName.trim() || undefined,
        });
        setSession(session, fullName.trim() || signupEmail.trim());
      } else if (role === "recruiter") {
        const session = await api.registerRecruiter({
          email: signupEmail.trim(),
          password: signupPassword,
          company_name: orgName.trim() || fullName.trim(),
        });
        setSession(session, orgName.trim() || signupEmail.trim());
      } else if (role === "academician") {
        const session = await api.registerAcademician({
          email: signupEmail.trim(),
          password: signupPassword,
          full_name: fullName.trim(),
          institution_name: orgName.trim() || "Partner Institution",
          department: "Computer Science",
          designation: "Faculty",
        });
        setSession(session, fullName.trim() || signupEmail.trim());
      } else {
        const session = await api.registerInstitution({
          email: signupEmail.trim(),
          password: signupPassword,
          institution_name: orgName.trim() || fullName.trim(),
          institution_code: orgName.trim().slice(0, 6).toUpperCase().replace(/[^A-Z0-9]/g, "") || "INST01",
          state: "India",
        });
        setSession(session, orgName.trim() || signupEmail.trim());
      }
      toast.success("Account created successfully.");
      onClose?.();
    } catch (caught) {
      const msg = caught instanceof ApiError ? caught.detail : "Registration failed. Please try again.";
      setError(msg);
      toast.error(msg);
    } finally {
      setBusy(false);
    }
  }

  async function submitForgot(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const resp = await api.forgotPassword({ email: forgotEmail.trim() });
      setForgotResp(resp);
      toast.success("Password reset instructions sent!");
    } catch (caught) {
      const msg = caught instanceof ApiError ? caught.detail : "Unable to send reset instructions.";
      setError(msg);
    } finally {
      setBusy(false);
    }
  }

  async function submitReset(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const resp = await api.resetPassword({ token: resetToken.trim(), new_password: newPassword });
      toast.success(resp.message || "Password updated.");
      if (resp.email) setLoginEmail(resp.email);
      setLoginPassword("");
      setMode("login");
      setForgotResp(null);
    } catch (caught) {
      const msg = caught instanceof ApiError ? caught.detail : "Password reset failed.";
      setError(msg);
    } finally {
      setBusy(false);
    }
  }

  async function handleGitHub() {
    setError(null);
    try {
      const data = await api.getGitHubLoginUrl(role);
      if (data.url) {
        window.location.href = data.url;
      }
    } catch (caught) {
      const msg = caught instanceof ApiError ? caught.detail : "GitHub sign-in unavailable.";
      setError(msg);
    }
  }

  function renderOAuthRow(targetRole: RegistrationRole, isSignup: boolean) {
    return (
      <>
        <div className={`flex items-center gap-3 text-[12px] text-[#686866] ${isSignup ? "my-3.5" : "my-5"}`}>
          <span className="h-px flex-1 bg-[#CDDED9]" />
          <span>Or continue with</span>
          <span className="h-px flex-1 bg-[#CDDED9]" />
        </div>

        <div className="grid grid-cols-2 gap-2.5 items-center">
          <div className="flex items-center justify-center h-[40px] w-full min-w-0">
            <GoogleLogin
              onSuccess={async (cred) => {
                if (!cred.credential) return;
                try {
                  const session = await api.loginGoogle({
                    credential: cred.credential,
                    role: targetRole,
                    company_name: isSignup ? orgName.trim() || undefined : undefined,
                  });
                  setSession(session, "Google User");
                  toast.success(isSignup ? "Account created with Google." : "Signed in successfully.");
                  onClose?.();
                } catch (caught) {
                  setError(caught instanceof ApiError ? caught.detail : "Google sign-in failed.");
                }
              }}
              onError={() => setError("Google sign-in failed.")}
              theme="outline"
              shape="pill"
              size="large"
              text={isSignup ? "signup_with" : "signin_with"}
            />
          </div>
          <button
            type="button"
            onClick={() => void handleGitHub()}
            className="lumina-auth-github-btn flex items-center justify-center gap-2 rounded-full border border-[#dadce0] h-[40px] text-[13.5px] font-medium text-[#181818] cursor-pointer transition-colors"
          >
            <svg viewBox="0 0 24 24" className="h-[18px] w-[18px] shrink-0" fill="#181818" aria-hidden="true">
              <path
                fillRule="evenodd"
                clipRule="evenodd"
                d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
              />
            </svg>
            <span>GitHub</span>
          </button>
        </div>
      </>
    );
  }

  const brandMark = (
    <div className="flex items-center gap-2.5">
      <img
        src={getBrandLogoSrc(isDarkMode)}
        alt="Lumina Intel Logo"
        className="h-7 w-7 object-contain bg-transparent shrink-0"
      />
      <span className="text-[19px] font-medium tracking-[-0.04em] text-[#181818] lumina-auth-brand-text">
        Lumina Intel
      </span>
    </div>
  );

  const authContent = (
    <div className="lumina-auth-light" data-mode={panelDataMode}>
        {/* Floating Top-Right Theme Switch & Close Button */}
        <div
          className={`absolute top-0 right-0 z-10 flex items-center gap-2.5 ${
            isModal ? "px-6 sm:px-8 py-4" : "px-6 sm:px-9 py-5"
          }`}
        >
          <ThemeToggle />
          {onClose && (
            <button
              type="button"
              disabled={busy}
              onClick={onClose}
              aria-label="Close authentication"
              className="auth-modal-close"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>

        {/* Left Pane: Sign In (or Forgot/Reset Password) */}
        <section className="auth-form-pane is-signin" aria-label="Sign in">
          <div className="w-full max-w-[420px]">
            <div className="lumina-auth-brand-inline mb-5">
              {brandMark}
            </div>
            {mode === "forgot_password" ? (
              <div className="space-y-5">
                <button
                  type="button"
                  onClick={() => { setMode("login"); setError(null); setForgotResp(null); }}
                  className="inline-flex items-center gap-1.5 text-[13px] text-[#036873] hover:underline bg-transparent border-0 cursor-pointer p-0"
                >
                  <ArrowLeft className="h-3.5 w-3.5" /> Back to sign in
                </button>
                <h1 className="text-[clamp(32px,3.1vw,42px)] font-normal tracking-[-0.05em] text-[#181818]">
                  Reset password
                </h1>
                <form onSubmit={submitForgot} className="grid gap-4">
                  <div className="grid gap-1.5">
                    <label htmlFor="light-forgot-email" className="text-[13px] text-[#686866]">
                      Email address
                    </label>
                    <input
                      id="light-forgot-email"
                      type="email"
                      required
                      value={forgotEmail}
                      onChange={(e) => setForgotEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="lumina-auth-input"
                    />
                  </div>
                  {error && <p role="alert" className="text-[12.5px] text-[#B52E25] lumina-auth-error">{error}</p>}
                  {forgotResp?.dev_token && (
                    <div className="rounded-xl border border-[#CDDED9] bg-[#E9F3F0] p-3 text-[12px] text-[#143B40] space-y-2">
                      <p>Development reset token generated.</p>
                      <button
                        type="button"
                        onClick={() => { setResetToken(forgotResp.dev_token || ""); setMode("reset_password"); }}
                        className="text-[#036873] font-semibold underline bg-transparent border-0 cursor-pointer p-0"
                      >
                        Continue to set new password →
                      </button>
                    </div>
                  )}
                  <button type="submit" disabled={busy} className="lumina-liquid-pill w-full">
                    {busy ? "Sending..." : "Send reset link"}
                  </button>
                </form>
              </div>
            ) : mode === "reset_password" ? (
              <div className="space-y-5">
                <button
                  type="button"
                  onClick={() => { setMode("login"); setError(null); }}
                  className="inline-flex items-center gap-1.5 text-[13px] text-[#036873] hover:underline bg-transparent border-0 cursor-pointer p-0"
                >
                  <ArrowLeft className="h-3.5 w-3.5" /> Back to sign in
                </button>
                <h1 className="text-[clamp(32px,3.1vw,42px)] font-normal tracking-[-0.05em] text-[#181818]">
                  New password
                </h1>
                <form onSubmit={submitReset} className="grid gap-4">
                  <div className="grid gap-1.5">
                    <label htmlFor="light-reset-token" className="text-[13px] text-[#686866]">Reset token</label>
                    <input id="light-reset-token" required value={resetToken} onChange={(e) => setResetToken(e.target.value)} className="lumina-auth-input" />
                  </div>
                  <div className="grid gap-1.5">
                    <label htmlFor="light-reset-pwd" className="text-[13px] text-[#686866]">New password</label>
                    <input id="light-reset-pwd" type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="lumina-auth-input" />
                  </div>
                  {error && <p role="alert" className="text-[12.5px] text-[#B52E25] lumina-auth-error">{error}</p>}
                  <button type="submit" disabled={busy} className="lumina-liquid-pill w-full">
                    {busy ? "Updating..." : "Update password"}
                  </button>
                </form>
              </div>
            ) : (
              <div>
                <h1 className="text-[clamp(34px,3.2vw,44px)] font-normal tracking-[-0.055em] leading-[1.08] text-[#181818] mb-6">
                  Sign in
                </h1>

                <form onSubmit={submitLogin} className="grid gap-4">
                  <div className="grid gap-1.5">
                    <label htmlFor="light-email-in" className="text-[13px] text-[#686866]">
                      Email address
                    </label>
                    <input
                      id="light-email-in"
                      type="email"
                      required
                      value={loginEmail}
                      onChange={(e) => setLoginEmail(e.target.value)}
                      placeholder="you@example.com"
                      autoComplete="email"
                      className="lumina-auth-input"
                    />
                  </div>

                  <div className="grid gap-1.5">
                    <div className="flex items-center justify-between">
                      <label htmlFor="light-password-in" className="text-[13px] text-[#686866]">
                        Password
                      </label>
                      <button
                        type="button"
                        onClick={() => { setMode("forgot_password"); setError(null); }}
                        className="text-[13px] font-medium text-[#036873] hover:underline bg-transparent border-0 p-0 cursor-pointer"
                      >
                        Forgot password?
                      </button>
                    </div>
                    <div className="relative">
                      <input
                        id="light-password-in"
                        type={showLoginPwd ? "text" : "password"}
                        required
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        placeholder="Enter your password"
                        autoComplete="current-password"
                        className="lumina-auth-input pr-14"
                      />
                      <button
                        type="button"
                        onClick={() => setShowLoginPwd((v) => !v)}
                        className="absolute right-2 top-1/2 -translate-y-1/2 text-[12px] text-[#686866] hover:text-[#181818] px-2 py-1 bg-transparent border-0 cursor-pointer"
                      >
                        {showLoginPwd ? "Hide" : "Show"}
                      </button>
                    </div>
                  </div>

                  {error && <p role="alert" className="text-[12.5px] text-[#B52E25] lumina-auth-error">{error}</p>}

                  <button type="submit" disabled={busy} className="lumina-liquid-pill w-full mt-1 overflow-hidden">
                    <LiquidEmberCanvas />
                    <span className="relative z-10 inline-flex items-center gap-2">
                      <LogIn className="h-4 w-4" aria-hidden="true" />
                      <span>{busy ? "Signing in..." : "Sign in"}</span>
                    </span>
                  </button>
                </form>

                {renderOAuthRow("student", false)}

                <details className="mt-5 pt-3 border-t border-[#CDDED9] text-[13px] text-[#686866]">
                  <summary className="cursor-pointer w-fit hover:text-[#181818]">
                    Explore demo accounts
                  </summary>
                  <div className="grid grid-cols-2 gap-2 mt-3">
                    {DEMO_ACCOUNTS.map((acct) => (
                      <button
                        key={acct.email}
                        type="button"
                        onClick={() => {
                          setLoginEmail(acct.email);
                          setLoginPassword("demo123");
                          setError(null);
                        }}
                        className="rounded-lg border border-[#CDDED9] bg-[#E9F3F0] hover:border-[#2DA69A] px-3 py-2 text-left cursor-pointer transition-colors"
                      >
                        <span className="block text-[12px] font-medium text-[#181818]">{acct.label}</span>
                        <span className="block text-[10.5px] text-[#686866] truncate">{acct.sub}</span>
                      </button>
                    ))}
                  </div>
                </details>
              </div>
            )}
          </div>
        </section>

        {/* Right Pane: Create Account */}
        <section className="auth-form-pane is-signup" aria-label="Create account">
          <div className="w-full max-w-[440px]">
            <h1 className="text-[clamp(30px,2.8vw,40px)] font-normal tracking-[-0.055em] leading-[1.06] text-[#181818] mb-3.5">
              Create an account
            </h1>

            <form onSubmit={submitSignup} className="grid gap-3">
              <div className="grid gap-1.5">
                <span className="text-[13px] text-[#686866]">Account type</span>
                <div className="grid grid-cols-2 gap-2">
                  {ROLE_OPTIONS.map((opt) => {
                    const active = role === opt.id;
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        aria-pressed={active}
                        onClick={() => setRole(opt.id)}
                        className={`flex items-center gap-2 rounded-[10px] border px-3 py-2.5 text-[13.5px] text-left cursor-pointer transition-colors ${
                          active
                            ? "border-[#2DA69A] bg-[#D8F2ED]/65 text-[#143B40] font-medium"
                            : "border-[#CDDED9] bg-[#E9F3F0] text-[#181818] hover:border-[#2DA69A]/50"
                        }`}
                      >
                        <RoleGlyph role={opt.id} />
                        <span>{opt.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="grid gap-1.5">
                  <label htmlFor="light-name" className="text-[13px] text-[#686866]">Full name</label>
                  <input
                    id="light-name"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Your name"
                    className="lumina-auth-input"
                  />
                </div>
                <div className="grid gap-1.5">
                  <label htmlFor="light-org" className="text-[13px] text-[#686866]">{activeRoleMeta.orgLabel}</label>
                  <input
                    id="light-org"
                    value={orgName}
                    onChange={(e) => setOrgName(e.target.value)}
                    placeholder={activeRoleMeta.orgPlaceholder}
                    className="lumina-auth-input"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="grid gap-1.5">
                  <label htmlFor="light-email-up" className="text-[13px] text-[#686866]">Email address</label>
                  <input
                    id="light-email-up"
                    type="email"
                    required
                    value={signupEmail}
                    onChange={(e) => setSignupEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="lumina-auth-input"
                  />
                </div>
                <div className="grid gap-1.5">
                  <label htmlFor="light-pwd-up" className="text-[13px] text-[#686866]">Password</label>
                  <div className="relative">
                    <input
                      id="light-pwd-up"
                      type={showSignupPwd ? "text" : "password"}
                      required
                      minLength={8}
                      value={signupPassword}
                      onChange={(e) => setSignupPassword(e.target.value)}
                      placeholder="8+ characters"
                      className="lumina-auth-input pr-12"
                    />
                    <button
                      type="button"
                      onClick={() => setShowSignupPwd((v) => !v)}
                      className="absolute right-1.5 top-1/2 -translate-y-1/2 text-[11.5px] text-[#686866] px-1.5 py-1 bg-transparent border-0 cursor-pointer"
                    >
                      {showSignupPwd ? "Hide" : "Show"}
                    </button>
                  </div>
                </div>
              </div>

              {error && <p role="alert" className="text-[12.5px] text-[#B52E25] lumina-auth-error">{error}</p>}

              <button type="submit" disabled={busy} className="lumina-liquid-pill w-full mt-1 overflow-hidden">
                <LiquidEmberCanvas />
                <span className="relative z-10 inline-flex items-center gap-2">
                  <UserPlus className="h-4 w-4" aria-hidden="true" />
                  <span>{busy ? "Creating..." : `Create ${activeRoleMeta.label.toLowerCase()} account`}</span>
                </span>
              </button>
            </form>

            {role !== "institution" && renderOAuthRow(role, true)}
          </div>
        </section>

        {/* Sliding Animated Teal Mesh Panel */}
        <aside className="auth-mesh-pane" aria-label="Switch between sign in and sign up">
          <div className="auth-mesh-bg" aria-hidden="true" />
          <div className="lumina-auth-brand-mesh">
            {brandMark}
          </div>
          <div className="relative z-10 max-w-[440px] space-y-6 pb-8">
            <h2 className="text-[clamp(36px,4.4vw,60px)] font-normal tracking-[-0.055em] leading-[1.02] text-[#143B40]">
              {panelDataMode === "signin"
                ? "Build your Skill Passport."
                : "Where evidence becomes opportunity."}
            </h2>
            <button
              type="button"
              onClick={() => {
                setMode(panelDataMode === "signin" ? "register" : "login");
                setError(null);
              }}
              className="lm-invert-ref is-light"
            >
              <span className="lm-arrow" aria-hidden="true">
                <ArrowRight className="h-[18px] w-[18px]" strokeWidth={2.2} />
              </span>
              <span className="lm-word">
                {panelDataMode === "signin" ? "Create an account" : "Sign in"}
              </span>
            </button>
          </div>
        </aside>
    </div>
  );

  if (isModal) {
    return authContent;
  }

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-[#FEFEFC]">
      {authContent}
    </div>
  );
}
