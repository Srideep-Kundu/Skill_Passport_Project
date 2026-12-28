import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Menu, X } from "lucide-react";
import { AuthPage } from "./AuthPage";
import { LandingPageLight } from "./LandingPageLight";
import { useTranslation } from "react-i18next";
import { LanguageSelector } from "../localization/LanguageSelector";
import { BrandLogo, getBrandLogoSrc } from "../components/BrandLogo";
import { ThemeToggle } from "../components/ThemeToggle";
import { useTheme } from "../theme/ThemeContext";

export interface LandingPageProps {
  isDarkMode?: boolean;
  onToggleTheme?: () => void;
  defaultAuthOpen?: boolean;
}

export function LandingPage({ defaultAuthOpen = false }: LandingPageProps) {
  const { t } = useTranslation();
  const { isDarkMode } = useTheme();
  const prefersReducedMotion = useReducedMotion();
  const [authModalOpen, setAuthModalOpen] = useState(defaultAuthOpen);
  const [authBusy, setAuthBusy] = useState(false);
  const authModalRef = useRef<HTMLDivElement | null>(null);
  const authTriggerRef = useRef<HTMLElement | null>(null);
  const [authRole, setAuthRole] = useState<"student" | "recruiter" | "academician" | "institution">("student");
  const [authMode, setAuthMode] = useState<"login" | "register" | "forgot_password" | "reset_password">("login");
  const [activeSection, setActiveSection] = useState<string>("home");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const syncAuthFromUrl = useCallback(() => {
    try {
      const params = new URLSearchParams(window.location.search);
      const token = params.get("token");
      const modeParam = params.get("mode");
      const ghCode = params.get("code");
      const ghState = params.get("state");

      if (ghCode) {
        setAuthRole(ghState && ghState.startsWith("recruiter:") ? "recruiter" : "student");
        setAuthMode("login");
        setAuthModalOpen(true);
      } else if (token || modeParam === "reset_password") {
        setAuthMode("reset_password");
        setAuthModalOpen(true);
      } else if (modeParam === "forgot_password") {
        setAuthMode("forgot_password");
        setAuthModalOpen(true);
      } else if (modeParam === "login") {
        setAuthMode("login");
        setAuthModalOpen(true);
      } else if (modeParam === "register" || modeParam === "signup") {
        setAuthMode("register");
        setAuthModalOpen(true);
      } else {
        setAuthModalOpen(defaultAuthOpen);
      }
    } catch {
      // Ignore URL parsing errors
    }
  }, [defaultAuthOpen]);

  // Check URL parameters for direct auth links, reset token, or GitHub OAuth callback
  useEffect(() => {
    syncAuthFromUrl();
    window.addEventListener("popstate", syncAuthFromUrl);
    return () => window.removeEventListener("popstate", syncAuthFromUrl);
  }, [syncAuthFromUrl]);

  const closeAuth = useCallback(() => {
    if (authBusy) return;
    setAuthModalOpen(false);
    try {
      const url = new URL(window.location.href);
      if (url.searchParams.has("mode")) {
        url.searchParams.delete("mode");
        const nextUrl = `${url.pathname}${url.search}${url.hash}`;
        window.history.replaceState({}, "", nextUrl);
      }
    } catch {
      // Ignore URL cleanup errors
    }
  }, [authBusy]);

  // Escape key, body scroll lock, focus trap & focus restoration for auth popup
  useEffect(() => {
    if (!authModalOpen) {
      if (authTriggerRef.current) {
        authTriggerRef.current.focus();
        authTriggerRef.current = null;
      }
      return;
    }

    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const focusTimer = window.setTimeout(() => {
      const root = authModalRef.current;
      if (!root) return;
      const firstInput = root.querySelector<HTMLElement>("input:not([disabled]), button:not([disabled])");
      firstInput?.focus();
    }, 60);

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        closeAuth();
        return;
      }
      if (event.key !== "Tab" || !authModalRef.current) return;
      const focusables = Array.from(
        authModalRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])'
        )
      ).filter((el) => el.offsetParent !== null);
      if (focusables.length === 0) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.clearTimeout(focusTimer);
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [authModalOpen, closeAuth]);

  const openAuth = (
    mode: "login" | "register" | "forgot_password" | "reset_password" = "login",
    role: "student" | "recruiter" | "academician" | "institution" = "student"
  ) => {
    if (document.activeElement instanceof HTMLElement) {
      authTriggerRef.current = document.activeElement;
    }
    setAuthMode(mode);
    setAuthRole(role);
    setAuthModalOpen(true);
    try {
      const url = new URL(window.location.href);
      url.searchParams.set("mode", mode);
      window.history.pushState({ authModal: mode }, "", `${url.pathname}${url.search}${url.hash}`);
    } catch {
      // Ignore history errors
    }
  };

  const authModal = (
    <AnimatePresence>
      {authModalOpen && (
        <motion.div
          key="lumina-auth-modal-overlay"
          initial={prefersReducedMotion ? { opacity: 1 } : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={prefersReducedMotion ? { opacity: 1 } : { opacity: 0 }}
          transition={{ duration: 0.24, ease: "easeOut" }}
          onClick={closeAuth}
          style={{
            backdropFilter: "blur(10px)",
            WebkitBackdropFilter: "blur(10px)",
          }}
          className={`auth-modal-overlay ${isDarkMode ? "is-dark" : ""}`}
        >
          <motion.div
            ref={authModalRef}
            key="lumina-auth-modal-dialog"
            initial={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, scale: 0.95, y: 16 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={
              prefersReducedMotion
                ? { opacity: 1 }
                : { opacity: 0, scale: 0.97, y: 10, transition: { duration: 0.22, ease: "easeIn" } }
            }
            transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
            onClick={(e) => e.stopPropagation()}
            style={{
              backdropFilter: isDarkMode ? "blur(28px) saturate(130%)" : "blur(28px) saturate(135%)",
              WebkitBackdropFilter: isDarkMode ? "blur(28px) saturate(130%)" : "blur(28px) saturate(135%)",
            }}
            role="dialog"
            aria-modal="true"
            aria-label="Authentication"
            className={`auth-modal ${isDarkMode ? "is-dark" : ""}`}
          >
            {isDarkMode ? (
              <div className="auth-modal-dark-scroll">
                <AuthPage
                  isModal
                  initialMode={authMode}
                  initialRole={authRole}
                  onClose={closeAuth}
                  onBusyChange={setAuthBusy}
                />
              </div>
            ) : (
              <AuthPage
                isModal
                initialMode={authMode}
                initialRole={authRole}
                onClose={closeAuth}
                onBusyChange={setAuthBusy}
              />
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );

  if (!isDarkMode) {
    return (
      <>
        <LandingPageLight onOpenAuth={openAuth} />
        {authModal}
      </>
    );
  }

  return (
    <div
      className={`relative min-h-screen w-full font-['Inter',sans-serif] ${
        isDarkMode
          ? "bg-[#000000] text-[#E8E6E3] selection:bg-[#63331C] selection:text-[#F2ECE6]"
          : "bg-[#FFFFFF] text-[#2B1A14] selection:bg-[#955025] selection:text-white"
      }`}
    >
      {/* ========================================================================= */}
      {/* 1. HERO SECTION + TOP NAVIGATION                                          */}
      {/* ========================================================================= */}
      <div className="relative min-h-screen w-full overflow-hidden flex flex-col justify-between">
        {/* Top Horizontal Navigation Bar (BG1 Metallic Copper in Light Mode, Blackened Metallic Copper in Dark Mode) */}
        <header
          style={{ background: "var(--bg1)" }}
          className={`lumina-header relative z-20 w-full ${
            isDarkMode
              ? "border-b border-[#63331C] text-[#E8E6E3]"
              : "border-b-[1.5px] border-[#955025] text-[#2B1A14]"
          }`}
        >
          <nav className="landing-nav mx-auto flex w-full max-w-[1280px] items-center justify-between gap-4 px-5 sm:px-8 py-4 sm:py-5">
            {/* Left Column: Brand logo */}
            <div className="landing-brand flex items-center justify-start shrink-0">
              <a
                href="#home"
                className="flex items-center gap-2.5 select-none"
              >
                <div
                  className={`h-9 w-9 flex items-center justify-center p-0.5 overflow-hidden shrink-0 ${
                    isDarkMode
                      ? "rounded-full border bg-[#100905] border-[#24150D]"
                      : "bg-transparent"
                  }`}
                >
                  <img
                    src={getBrandLogoSrc(isDarkMode)}
                    alt="Lumina Intel Logo"
                    className="h-full w-full object-contain bg-transparent"
                  />
                </div>
                <span
                  className={`font-['Inter',sans-serif] text-[18px] sm:text-[20px] font-extrabold tracking-tight ${
                    isDarkMode ? "text-[#E8E6E3]" : "text-[#2B1A14]"
                  }`}
                >
                  LUMINA INTEL
                </span>
              </a>
            </div>

            {/* Center Column: Horizontal Links */}
            <div
              className={`hidden md:flex items-center justify-center gap-7 lg:gap-10 text-[14px] font-medium ${
                isDarkMode ? "text-[#C8C4C0]" : "text-[#2B1A14]"
              }`}
            >
              {[
                { id: "problem", label: "The Problem" },
                { id: "pipeline", label: "Verification Engine" },
                { id: "matching", label: "Explainable Matching" },
                { id: "ecosystem", label: "Ecosystem" },
              ].map((link) => {
                const active = activeSection === link.id;
                return (
                  <a
                    key={link.id}
                    href={`#${link.id}`}
                    onClick={() => setActiveSection(link.id)}
                    className={`rounded-lg px-2.5 py-1 transition-colors ${
                      active
                        ? isDarkMode
                          ? "bg-[#000000] border border-[#63331C] text-[#E8E6E3] font-semibold"
                          : "bg-[#2B1A14] text-[#FFFFFF] font-semibold"
                        : isDarkMode
                        ? "border border-transparent hover:text-[#E8E6E3] hover:bg-black/25"
                        : "hover:bg-[#2B1A14]/10"
                    }`}
                  >
                    {link.label}
                  </a>
                );
              })}
            </div>

            {/* Right Column: Language + Theme Toggle + Sign In + CTA */}
            <div className="landing-actions flex items-center justify-end gap-2.5 sm:gap-3.5 shrink-0">
              <LanguageSelector compact />
              <ThemeToggle />
              <button
                type="button"
                onClick={() => openAuth("login")}
                className={`text-[14px] font-medium px-2.5 py-1.5 rounded-lg transition-colors cursor-pointer ${
                  isDarkMode
                    ? "text-[#C8C4C0] hover:text-[#E8E6E3] hover:bg-black/25"
                    : "text-[#2B1A14] hover:bg-[#2B1A14]/10"
                }`}
              >
                {t("common.signIn")}
              </button>
              <button
                type="button"
                onClick={() => openAuth("register")}
                className={`pill-btn pill-btn-sm text-[13px] px-5 py-2 transition-colors duration-150 cursor-pointer ${
                  isDarkMode
                    ? "bg-[#63331C] border border-[#89502D] hover:bg-[#754126] text-[#F2ECE6]"
                    : "bg-[#955025] hover:bg-[#754321] text-white"
                }`}
              >
                {t("landing.cta")}
              </button>
              <button
                type="button"
                onClick={() => setMobileNavOpen((prev) => !prev)}
                aria-label={mobileNavOpen ? "Close navigation menu" : "Open navigation menu"}
                aria-expanded={mobileNavOpen}
                className={`md:hidden inline-flex h-8 w-8 items-center justify-center rounded-lg border cursor-pointer ${
                  isDarkMode
                    ? "border-[#303030] bg-[#050505] text-[#E8E6E3] hover:bg-[#0A0A0A]"
                    : "border-[#955025]/40 bg-[#FFFFFF]/90 text-[#2B1A14] hover:bg-[#F8F3EE]"
                }`}
              >
                {mobileNavOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
              </button>
            </div>
          </nav>

          {/* Responsive Mobile Nav Panel */}
          {mobileNavOpen && (
            <div
              className={`md:hidden border-t px-5 py-3 flex flex-col gap-1.5 ${
                isDarkMode
                  ? "border-[#63331C] bg-[#050505] text-[#E8E6E3]"
                  : "border-[#955025]/40 bg-[#FFFFFF] text-[#2B1A14]"
              }`}
            >
              {[
                { id: "problem", label: "The Problem" },
                { id: "pipeline", label: "Verification Engine" },
                { id: "matching", label: "Explainable Matching" },
                { id: "ecosystem", label: "Ecosystem" },
              ].map((link) => (
                <a
                  key={link.id}
                  href={`#${link.id}`}
                  onClick={() => {
                    setActiveSection(link.id);
                    setMobileNavOpen(false);
                  }}
                  className={`rounded-lg px-3 py-2 text-sm font-medium ${
                    activeSection === link.id
                      ? isDarkMode
                        ? "bg-[#000000] border border-[#63331C] text-[#E8E6E3]"
                        : "bg-[#2B1A14] text-white"
                      : isDarkMode
                      ? "text-[#C8C4C0] hover:bg-[#0A0A0A] hover:text-[#E8E6E3]"
                      : "text-[#2B1A14] hover:bg-[#F8F3EE]"
                  }`}
                >
                  {link.label}
                </a>
              ))}
            </div>
          )}
        </header>

        {/* Hero Content Area: Centered Vertically and Horizontally. Max-width: 1280px */}
        <main className="relative z-10 flex flex-1 flex-col items-center justify-center text-center px-6 py-16 max-w-[1280px] mx-auto my-auto w-full">
          {/* Staggered Entrance Item 01: Heading */}
          <div className="animate-fade-rise flex flex-col items-center">
            <h1
              className="font-['Inter',sans-serif] font-medium text-[44px] sm:text-[60px] md:text-[76px] leading-[1.05] tracking-tight text-[#0f172a] max-w-[1000px] text-balance"
            >
              {t("landing.headline")}
            </h1>
          </div>

          {/* Staggered Entrance Item 02: Paragraph */}
          <p
            className="animate-fade-rise-delay mt-6 max-w-[670px] text-[16px] sm:text-[18px] font-normal leading-[1.625] text-slate-700 text-balance"
          >
            {t("landing.body")}
          </p>

          {/* Staggered Entrance Item 03: Main CTA Button */}
          <div className="animate-fade-rise-delay-2 mt-[40px] flex flex-wrap items-center justify-center gap-4">
            <button
              type="button"
              onClick={() => openAuth("register")}
              className="pill-btn text-[16px] px-12 py-4 bg-[#000000] text-white hover:scale-105 shadow-xl transition-all duration-200 cursor-pointer font-medium"
            >
              {t("landing.cta")}
            </button>
          </div>
        </main>

        {/* Bottom Editorial Status Bar */}
        <div className="relative z-10 border-t border-slate-200/60 px-8 py-4 max-w-[1280px] mx-auto w-full flex flex-col sm:flex-row items-center justify-between text-[11px] font-mono text-slate-600 gap-2">
          <span>DETERMINISTIC COMPUTE ENGINE · PERSISTED FORMULA VERSION</span>
          <span>PGVECTOR COSINE EMBEDDINGS + EVIDENCE PROVENANCE</span>
        </div>
      </div>

      {/* ========================================================================= */}
      {/* 2. SECTION 01: THE RECRUITMENT CRISIS (WARM EDITORIAL LUXURY)             */}
      {/* ========================================================================= */}
      <section id="problem" className="relative z-10 bg-[#F7F5F0] border-b border-[#E5E1D8] px-6 py-28 sm:px-12">
        <div className="max-w-[1280px] mx-auto">
          <div className="mb-4 font-mono text-[11px] uppercase tracking-widest text-[#B08D57] font-semibold flex items-center gap-2">
            <span className="h-1.5 w-1.5 rounded-full bg-[#B08D57]" />
            SECTION 01 / RECRUITMENT CRISIS
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-start">
            <div className="lg:col-span-6">
              <h2 className="font-['Inter',sans-serif] text-4xl sm:text-5xl md:text-6xl font-normal leading-[1.05] tracking-tight text-[#111827]">
                Claims are easy. <br />
                <em className="not-italic text-[#475569]">Evidence is harder.</em>
              </h2>
            </div>
            <div className="lg:col-span-6 space-y-6 text-[#475569] text-sm sm:text-base leading-relaxed">
              <p>
                Traditional hiring relies on unverified resume claims, self-declared buzzwords, and opaque AI screeners that discard qualified talent or introduce demographic proxy bias.
              </p>
              <p>
                Lumina Intel replaces resume noise with an auditable evidence graph. Every technical competency claimed by a student is anchored to concrete source artifacts: GitHub commit histories, verified project repositories, diagnostic assessments, and certification records.
              </p>
              <div className="pt-6 border-t border-[#E5E1D8] grid grid-cols-2 gap-6 font-mono text-xs">
                <div className="bg-[#FFFFFF] border border-[#E5E1D8] rounded-[16px] p-5 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
                  <div className="font-['Inter',sans-serif] text-[#111827] text-3xl font-normal">
                    0%
                  </div>
                  <div className="text-[#64748B] mt-1 uppercase text-[11px] tracking-wide">Black-Box LLM Scoring</div>
                </div>
                <div className="bg-[#FFFFFF] border border-[#E5E1D8] rounded-[16px] p-5 shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
                  <div className="font-['Inter',sans-serif] text-[#111827] text-3xl font-normal">
                    100%
                  </div>
                  <div className="text-[#64748B] mt-1 uppercase text-[11px] tracking-wide">Evidence Provenance</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 3. SECTION 02: EVIDENCE TO SKILL PIPELINE                                 */}
      {/* ========================================================================= */}
      <section id="pipeline" className="relative z-10 bg-[#FFFFFF] border-b border-[#E5E1D8] px-6 py-28 sm:px-12">
        <div className="max-w-[1280px] mx-auto">
          <div className="mb-4 font-mono text-[11px] uppercase tracking-widest text-[#B08D57] font-semibold flex items-center gap-2">
            <span className="h-1.5 w-1.5 rounded-full bg-[#B08D57]" />
            SECTION 02 / PROVENANCE ARCHITECTURE
          </div>
          <h2 className="font-['Inter',sans-serif] text-4xl sm:text-5xl md:text-6xl font-normal leading-[1.05] tracking-tight text-[#111827] mb-16">
            From raw artifacts to <em className="not-italic text-[#475569]">verifiable skills.</em>
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
            <div className="bg-[#F7F5F0] border border-[#E5E1D8] rounded-[16px] p-6 shadow-[0_8px_30px_rgba(17,24,39,0.04)] hover:border-[#B08D57]/50 transition-all duration-300">
              <div className="font-mono text-xs text-[#B08D57] mb-3 font-semibold tracking-wider">01 / SUBMISSION</div>
              <h3 className="font-['Inter',sans-serif] text-2xl font-normal text-[#111827] mb-2">
                Raw Evidence Ingestion
              </h3>
              <p className="text-xs leading-relaxed text-[#475569] font-sans">
                PDF resumes, LinkedIn exports, GitHub commit audits, and technical assessment records stored securely with SHA-256 fingerprints.
              </p>
            </div>

            <div className="bg-[#F7F5F0] border border-[#E5E1D8] rounded-[16px] p-6 shadow-[0_8px_30px_rgba(17,24,39,0.04)] hover:border-[#B08D57]/50 transition-all duration-300">
              <div className="font-mono text-xs text-[#B08D57] mb-3 font-semibold tracking-wider">02 / EXTRACTION</div>
              <h3 className="font-['Inter',sans-serif] text-2xl font-normal text-[#111827] mb-2">
                Structured Schema Extraction
              </h3>
              <p className="text-xs leading-relaxed text-[#475569] font-sans">
                Async Redis workers extract explicit technical competencies with exact text span evidence, strictly bounded against hallucination.
              </p>
            </div>

            <div className="bg-[#F7F5F0] border border-[#E5E1D8] rounded-[16px] p-6 shadow-[0_8px_30px_rgba(17,24,39,0.04)] hover:border-[#B08D57]/50 transition-all duration-300">
              <div className="font-mono text-xs text-[#B08D57] mb-3 font-semibold tracking-wider">03 / NORMALIZATION</div>
              <h3 className="font-['Inter',sans-serif] text-2xl font-normal text-[#111827] mb-2">
                Canonical Taxonomy
              </h3>
              <p className="text-xs leading-relaxed text-[#475569] font-sans">
                Extracted labels map into canonical skill entities with pgvector semantic embeddings, normalizing aliases across languages and frameworks.
              </p>
            </div>

            <div className="bg-[#F7F5F0] border border-[#E5E1D8] rounded-[16px] p-6 shadow-[0_8px_30px_rgba(17,24,39,0.04)] hover:border-[#B08D57]/50 transition-all duration-300">
              <div className="font-mono text-xs text-[#B08D57] mb-3 font-semibold tracking-wider">04 / VERIFICATION</div>
              <h3 className="font-['Inter',sans-serif] text-2xl font-normal text-[#111827] mb-2">
                Tiered Multipliers
              </h3>
              <p className="text-xs leading-relaxed text-[#475569] font-sans">
                Tier multipliers scale effective confidence: Verified (1.00x), Partially Verified (0.85x), and Unverified (0.65x).
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 4. SECTION 03: EXPLAINABLE DETERMINISTIC MATCHING                         */}
      {/* ========================================================================= */}
      <section id="matching" className="relative z-10 bg-[#F7F5F0] border-b border-[#E5E1D8] px-6 py-28 sm:px-12">
        <div className="max-w-[1280px] mx-auto">
          <div className="mb-4 font-mono text-[11px] uppercase tracking-widest text-[#B08D57] font-semibold flex items-center gap-2">
            <span className="h-1.5 w-1.5 rounded-full bg-[#B08D57]" />
            SECTION 03 / DETERMINISTIC COMPUTATION
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-start">
            <div className="lg:col-span-5">
              <h2 className="font-['Inter',sans-serif] text-4xl sm:text-5xl font-normal leading-[1.05] tracking-tight text-[#111827] mb-6">
                Auditable scoring. <br />
                <em className="not-italic text-[#475569]">Zero black-box decisions.</em>
              </h2>
              <p className="text-sm leading-relaxed text-[#475569] mb-6">
                Our matching pipeline is a pure mathematical calculation. Every match score is broken down into three verifiable scoring components persisted directly to the database.
              </p>
              <div className="p-5 rounded-[16px] border border-[#111827] bg-[#111827] font-mono text-xs text-[#FFFFFF] shadow-lg">
                <div className="text-[#B08D57] mb-2 font-semibold tracking-wider">// SCORING SPECIFICATION</div>
                <div className="text-[#EFEBE3] font-mono">final_score = clamp(0.65 * D + 0.25 * S + 0.10 * V, 0, 1)</div>
              </div>
            </div>

            <div className="lg:col-span-7 space-y-4 font-mono text-xs">
              <div className="border border-[#E5E1D8] p-5 rounded-[16px] bg-[#FFFFFF] shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
                <div className="flex justify-between text-[#64748B] mb-1 font-semibold">
                  <span className="text-[#111827]">D = EXACT OVERLAP</span>
                  <span className="text-[#B08D57]">65% WEIGHT</span>
                </div>
                <p className="text-[#475569] font-sans text-xs">
                  Weighted intersection of required canonical skills possessed by candidate with effective confidence weighting.
                </p>
              </div>

              <div className="border border-[#E5E1D8] p-5 rounded-[16px] bg-[#FFFFFF] shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
                <div className="flex justify-between text-[#64748B] mb-1 font-semibold">
                  <span className="text-[#111827]">S = SEMANTIC SIMILARITY</span>
                  <span className="text-[#B08D57]">25% WEIGHT</span>
                </div>
                <p className="text-[#475569] font-sans text-xs">
                  Cosine distance across unmatched required skills using 768-dim taxonomy embeddings, with similarity below 0.75 clamped to zero.
                </p>
              </div>

              <div className="border border-[#E5E1D8] p-5 rounded-[16px] bg-[#FFFFFF] shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
                <div className="flex justify-between text-[#64748B] mb-1 font-semibold">
                  <span className="text-[#111827]">V = VERIFICATION ADJUSTMENT</span>
                  <span className="text-[#B08D57]">10% WEIGHT</span>
                </div>
                <p className="text-[#475569] font-sans text-xs">
                  Independent adjustment derived from the persisted verification tiers of matched, evidence-backed skills.
                </p>
              </div>

              <div className="border border-[#E5E1D8] p-5 rounded-[16px] bg-[#FFFFFF] shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
                <div className="flex justify-between text-[#64748B] mb-1 font-semibold">
                  <span className="text-[#111827]">FAIRNESS GUARANTEE</span>
                  <span className="text-[#4F6F5A] font-bold">RESTRICTED VIEW</span>
                </div>
                <p className="text-[#475569] font-sans text-xs">
                  Protected attributes (name, gender, age, college tier, GPA) are physically excluded from the matching query via restricted PostgreSQL view.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 5. SECTION 04: FOUR-PERSONA ECOSYSTEM                                     */}
      {/* ========================================================================= */}
      <section id="ecosystem" className="relative z-10 bg-[#FFFFFF] border-b border-[#E5E1D8] px-6 py-28 sm:px-12">
        <div className="max-w-[1280px] mx-auto">
          <div className="mb-4 font-mono text-[11px] uppercase tracking-widest text-[#B08D57] font-semibold flex items-center gap-2">
            <span className="h-1.5 w-1.5 rounded-full bg-[#B08D57]" />
            SECTION 04 / COLLABORATIVE ECOSYSTEM
          </div>
          <h2 className="font-['Inter',sans-serif] text-4xl sm:text-5xl md:text-6xl font-normal leading-[1.05] tracking-tight text-[#111827] mb-16">
            Built for the entire <em className="not-italic text-[#475569]">academic-industry lifecycle.</em>
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <div className="bg-[#F7F5F0] border border-[#E5E1D8] rounded-[16px] p-7 shadow-[0_8px_30px_rgba(17,24,39,0.04)] hover:shadow-[0_12px_35px_rgba(17,24,39,0.08)] hover:border-[#B08D57]/60 transition-all duration-300 flex flex-col justify-between h-full">
              <div>
                <div className="font-mono text-xs text-[#B08D57] mb-2 font-semibold tracking-wider">01 / CANDIDATES</div>
                <h3 className="font-['Inter',sans-serif] text-2xl font-normal text-[#111827] mb-3">
                  Student
                </h3>
                <p className="text-xs leading-relaxed text-[#475569] mb-6 font-sans">
                  Build an undeniable, evidence-backed skill dossier. Discover matched internships, identify skill gaps, and form complementary project teams.
                </p>
              </div>
              <button
                type="button"
                onClick={() => openAuth("register", "student")}
                className="text-xs font-mono uppercase tracking-wider text-[#111827] hover:text-[#B08D57] font-semibold text-left transition-colors cursor-pointer"
              >
                Enter as Student →
              </button>
            </div>

            <div className="bg-[#F7F5F0] border border-[#E5E1D8] rounded-[16px] p-7 shadow-[0_8px_30px_rgba(17,24,39,0.04)] hover:shadow-[0_12px_35px_rgba(17,24,39,0.08)] hover:border-[#B08D57]/60 transition-all duration-300 flex flex-col justify-between h-full">
              <div>
                <div className="font-mono text-xs text-[#B08D57] mb-2 font-semibold tracking-wider">02 / HIRING</div>
                <h3 className="font-['Inter',sans-serif] text-2xl font-normal text-[#111827] mb-3">
                  Recruiter
                </h3>
                <p className="text-xs leading-relaxed text-[#475569] mb-6 font-sans">
                  Post technical internships with weighted requirements. Review ranked candidates with full mathematical score breakdowns and verified evidence.
                </p>
              </div>
              <button
                type="button"
                onClick={() => openAuth("register", "recruiter")}
                className="text-xs font-mono uppercase tracking-wider text-[#111827] hover:text-[#B08D57] font-semibold text-left transition-colors cursor-pointer"
              >
                Enter as Recruiter →
              </button>
            </div>

            <div className="bg-[#F7F5F0] border border-[#E5E1D8] rounded-[16px] p-7 shadow-[0_8px_30px_rgba(17,24,39,0.04)] hover:shadow-[0_12px_35px_rgba(17,24,39,0.08)] hover:border-[#B08D57]/60 transition-all duration-300 flex flex-col justify-between h-full">
              <div>
                <div className="font-mono text-xs text-[#B08D57] mb-2 font-semibold tracking-wider">03 / SCHOLARS</div>
                <h3 className="font-['Inter',sans-serif] text-2xl font-normal text-[#111827] mb-3">
                  Faculty
                </h3>
                <p className="text-xs leading-relaxed text-[#475569] mb-6 font-sans">
                  Engage in industrial training, submit R&D grant proposals, manage joint student research workspaces, and advise student project capstones.
                </p>
              </div>
              <button
                type="button"
                onClick={() => openAuth("register", "academician")}
                className="text-xs font-mono uppercase tracking-wider text-[#111827] hover:text-[#B08D57] font-semibold text-left transition-colors cursor-pointer"
              >
                Enter as Faculty →
              </button>
            </div>

            <div className="bg-[#F7F5F0] border border-[#E5E1D8] rounded-[16px] p-7 shadow-[0_8px_30px_rgba(17,24,39,0.04)] hover:shadow-[0_12px_35px_rgba(17,24,39,0.08)] hover:border-[#B08D57]/60 transition-all duration-300 flex flex-col justify-between h-full">
              <div>
                <div className="font-mono text-xs text-[#B08D57] mb-2 font-semibold tracking-wider">04 / LEADERSHIP</div>
                <h3 className="font-['Inter',sans-serif] text-2xl font-normal text-[#111827] mb-3">
                  Institution
                </h3>
                <p className="text-xs leading-relaxed text-[#475569] mb-6 font-sans">
                  Real-time institutional intelligence: cohort readiness, curriculum gap analysis, placement outcome funnels, and corporate partnership tracking.
                </p>
              </div>
              <button
                type="button"
                onClick={() => openAuth("register", "institution")}
                className="text-xs font-mono uppercase tracking-wider text-[#111827] hover:text-[#B08D57] font-semibold text-left transition-colors cursor-pointer"
              >
                Enter as Institution →
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 6. CLOSING CALL TO ACTION & FOOTER                                        */}
      {/* ========================================================================= */}
      <footer className="relative z-10 bg-[#F7F5F0] px-6 py-24 sm:px-12 border-t border-[#E5E1D8]">
        <div className="max-w-[1280px] mx-auto">
          <div className="text-center max-w-3xl mx-auto mb-16">
            <h2 className="font-['Inter',sans-serif] text-4xl sm:text-6xl font-normal leading-[1.0] text-[#111827] mb-6">
              Ready to make your skills <em className="not-italic text-[#475569]">undeniable?</em>
            </h2>
            <p className="text-sm sm:text-base text-[#475569] leading-relaxed mb-8">
              Build an evidence-backed Lumina Intel from submitted records, or sign in to access your institutional workspace.
            </p>
            <button
              type="button"
              onClick={() => openAuth("register")}
              className="pill-btn pill-btn-hero lumina-btn-cta text-[16px] font-medium cursor-pointer shadow-xl hover:shadow-2xl transition-all"
            >
              Find my dream
            </button>
          </div>

          <div className="grid gap-4 border-t border-[#E5E1D8] pt-8 md:grid-cols-3">
            <section id="privacy" className="border border-[#E5E1D8] bg-[#FFFFFF] rounded-[16px] p-5 text-xs text-[#475569] shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
              <h3 className="font-mono text-[#111827] font-semibold">Privacy notice</h3>
              <p className="mt-2 leading-relaxed">Evidence records, student verification profiles, and recruiter consent boundaries are cryptographically auditable.</p>
            </section>
            <section id="terms" className="border border-[#E5E1D8] bg-[#FFFFFF] rounded-[16px] p-5 text-xs text-[#475569] shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
              <h3 className="font-mono text-[#111827] font-semibold">Platform terms</h3>
              <p className="mt-2 leading-relaxed">Evidence provenance, account identity authorization, and deterministic matching standards are strictly enforced.</p>
            </section>
            <section id="security" className="border border-[#E5E1D8] bg-[#FFFFFF] rounded-[16px] p-5 text-xs text-[#475569] shadow-[0_8px_30px_rgba(17,24,39,0.04)]">
              <h3 className="font-mono text-[#111827] font-semibold">Security overview</h3>
              <p className="mt-2 leading-relaxed">Role-based access, evidence SHA-256 provenance, and restricted matching views protect student data at all times.</p>
            </section>
          </div>

          <div className="mt-8 flex flex-col sm:flex-row items-center justify-between text-xs text-[#64748B] font-mono gap-4">
            <div className="flex items-center gap-2">
              <BrandLogo />
              <span>© {new Date().getFullYear()} Lumina Intel Platform. All rights reserved.</span>
            </div>
            <div className="flex items-center gap-6">
              <a href="#privacy" className="hover:text-[#111827] transition-colors">Privacy</a>
              <a href="#terms" className="hover:text-[#111827] transition-colors">Terms</a>
              <a href="#security" className="hover:text-[#111827] transition-colors">Security Provenance</a>
            </div>
          </div>
        </div>
      </footer>

      {/* ========================================================================= */}
      {/* 7. MODAL AUTH DIALOG                                                      */}
      {/* ========================================================================= */}
      {authModal}
    </div>
  );
}
