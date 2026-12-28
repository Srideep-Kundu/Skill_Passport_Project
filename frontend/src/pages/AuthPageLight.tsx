import { useEffect, useState } from "react";
import { ArrowRight, LogIn, UserPlus, GraduationCap, Briefcase, BookOpen, Building2, X, ArrowLeft } from "lucide-react";
import { GoogleLogin } from "@react-oauth/google";
import { toast } from "sonner";
import { ApiError, api } from "../api";
import type { ForgotPasswordResponse } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { LIGHT_MODE_LOGO_SRC } from "../components/BrandLogo";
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
  const [mode, setMode] = useState<Mode>(initialMode);
  const [role, setRole] = useState<RegistrationRole>(initialRole);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    onBusyChange?.(busy);
  }, [busy, onBusyChange]);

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
      const data = await api.getGitHubLoginUrl(role === "recruiter" ? "recruiter" : "student");
      if (data.url) {
        window.location.href = data.url;
      }
    } catch (caught) {
      const msg = caught instanceof ApiError ? caught.detail : "GitHub sign-in unavailable.";
      setError(msg);
    }
  }

  const authContent = (
    <div className="lumina-auth-light" data-mode={panelDataMode}>
        {/* Floating Top Brand & Theme Switch */}
        <div
          className={`absolute top-0 left-0 right-0 z-10 flex items-center justify-between pointer-events-none ${
            isModal ? "px-6 sm:px-8 py-4" : "px-6 sm:px-9 py-5"
          }`}
        >
          <div className="flex items-center gap-2.5 pointer-events-auto">
            <img
              src={LIGHT_MODE_LOGO_SRC}
              alt="Lumina Intel Logo"
              className="h-7 w-7 object-contain bg-transparent shrink-0"
            />
            <span className="text-[19px] font-medium tracking-[-0.04em] text-[#181818]">
              Lumina Intel
            </span>
          </div>

          <div className="flex items-center gap-2.5 pointer-events-auto">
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
        </div>

        {/* Left Pane: Sign In (or Forgot/Reset Password) */}
        <section className="auth-form-pane is-signin" aria-label="Sign in">
          <div className="w-full max-w-[420px]">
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
                  {error && <p className="text-[12.5px] text-[#B52E25]">{error}</p>}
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
                  {error && <p className="text-[12.5px] text-[#B52E25]">{error}</p>}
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

                  {error && <p className="text-[12.5px] text-[#B52E25]">{error}</p>}

                  <button type="submit" disabled={busy} className="lumina-liquid-pill w-full mt-1 overflow-hidden">
                    <LiquidEmberCanvas />
                    <span className="relative z-10 inline-flex items-center gap-2">
                      <LogIn className="h-4 w-4" aria-hidden="true" />
                      <span>{busy ? "Signing in..." : "Sign in"}</span>
                    </span>
                  </button>
                </form>

                <div className="flex items-center gap-3 text-[12px] text-[#686866] my-5">
                  <span className="h-px flex-1 bg-[#CDDED9]" />
                  <span>Or continue with</span>
                  <span className="h-px flex-1 bg-[#CDDED9]" />
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div className="flex items-center justify-center rounded-full border border-[#CDDED9] bg-[#FEFEFC] h-[42px] overflow-hidden">
                    <GoogleLogin
                      onSuccess={async (cred) => {
                        if (!cred.credential) return;
                        try {
                          const session = await api.loginGoogle({
                            credential: cred.credential,
                            role: "student",
                          });
                          setSession(session, "Google User");
                          onClose?.();
                        } catch (caught) {
                          setError(caught instanceof ApiError ? caught.detail : "Google sign-in failed.");
                        }
                      }}
                      onError={() => setError("Google sign-in failed.")}
                      theme="outline"
                      shape="pill"
                      size="medium"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleGitHub()}
                    className="flex items-center justify-center gap-2 rounded-full border border-[#CDDED9] bg-[#FEFEFC] hover:bg-[#E1EEEA] h-[42px] text-[13.5px] text-[#181818] cursor-pointer transition-colors"
                  >
                    <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.7">
                      <path d="M9 19c-4 1-4-2-6-2m12 5v-3.9a3.4 3.4 0 0 0-.9-2.6c3-.3 6-1.5 6-6.6a5 5 0 0 0-1.4-3.5 4.7 4.7 0 0 0-.2-3.5S17.4 1.5 15 3.2a13 13 0 0 0-6 0C6.6 1.5 5.5 1.9 5.5 1.9a4.7 4.7 0 0 0-.2 3.5 5 5 0 0 0-1.4 3.5c0 5.1 3 6.3 6 6.6a3.4 3.4 0 0 0-.9 2.6V22" />
                    </svg>
                    <span>GitHub</span>
                  </button>
                </div>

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
            <h1 className="text-[clamp(32px,3vw,42px)] font-normal tracking-[-0.055em] leading-[1.08] text-[#181818] mb-5">
              Create an account
            </h1>

            <form onSubmit={submitSignup} className="grid gap-3.5">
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

              {error && <p className="text-[12.5px] text-[#B52E25]">{error}</p>}

              <button type="submit" disabled={busy} className="lumina-liquid-pill w-full mt-1 overflow-hidden">
                <LiquidEmberCanvas />
                <span className="relative z-10 inline-flex items-center gap-2">
                  <UserPlus className="h-4 w-4" aria-hidden="true" />
                  <span>{busy ? "Creating..." : `Create ${activeRoleMeta.label.toLowerCase()} account`}</span>
                </span>
              </button>
            </form>
          </div>
        </section>

        {/* Sliding Animated Teal Mesh Panel */}
        <aside className="auth-mesh-pane" aria-label="Switch between sign in and sign up">
          <div className="auth-mesh-bg" aria-hidden="true" />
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
