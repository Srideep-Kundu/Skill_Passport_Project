import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { AuthPage } from "./AuthPage";
import { LandingPageLight } from "./LandingPageLight";
import { useTheme } from "../theme/ThemeContext";

export interface LandingPageProps {
  isDarkMode?: boolean;
  onToggleTheme?: () => void;
  defaultAuthOpen?: boolean;
}

export function LandingPage({ defaultAuthOpen = false }: LandingPageProps) {
  const { isDarkMode } = useTheme();
  const prefersReducedMotion = useReducedMotion();
  const [authModalOpen, setAuthModalOpen] = useState(defaultAuthOpen);
  const [authBusy, setAuthBusy] = useState(false);
  const authModalRef = useRef<HTMLDivElement | null>(null);
  const authTriggerRef = useRef<HTMLElement | null>(null);
  const [authRole, setAuthRole] = useState<"student" | "recruiter" | "academician" | "institution">("student");
  const [authMode, setAuthMode] = useState<"login" | "register" | "forgot_password" | "reset_password">("login");

  const syncAuthFromUrl = useCallback(() => {
    try {
      const params = new URLSearchParams(window.location.search);
      const token = params.get("token");
      const modeParam = params.get("mode");
      const ghCode = params.get("code");
      const ghState = params.get("state");

      if (ghCode) {
        if (ghState?.startsWith("recruiter:")) {
          setAuthRole("recruiter");
        } else if (ghState?.startsWith("academician:")) {
          setAuthRole("academician");
        } else if (ghState?.startsWith("institution:")) {
          setAuthRole("institution");
        } else {
          setAuthRole("student");
        }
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

  return (
    <>
      <LandingPageLight onOpenAuth={openAuth} />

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
                backdropFilter: isDarkMode ? "blur(28px) saturate(120%)" : "blur(28px) saturate(135%)",
                WebkitBackdropFilter: isDarkMode ? "blur(28px) saturate(120%)" : "blur(28px) saturate(135%)",
              }}
              role="dialog"
              aria-modal="true"
              aria-label="Authentication"
              className={`auth-modal ${isDarkMode ? "is-dark" : ""}`}
            >
              <AuthPage
                isModal
                initialMode={authMode}
                initialRole={authRole}
                onClose={closeAuth}
                onBusyChange={setAuthBusy}
              />
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
