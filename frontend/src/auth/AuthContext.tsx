import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { PropsWithChildren } from "react";
import { api, type AuthenticatedUser, type AuthSession, type Role } from "../api";

export interface StoredSession extends AuthSession {
  email: string;
}

interface AuthContextValue {
  session: StoredSession | null;
  userProfile: AuthenticatedUser | null;
  setSession: (session: AuthSession, email: string) => void;
  setUserProfile: (profile: AuthenticatedUser | null) => void;
  refreshUserProfile: () => Promise<void>;
  signOut: () => void;
  hasRole: (...roles: Role[]) => boolean;
  justLoggedIn: boolean;
  completePostLoginTransition: () => void;
}

const storageKey = "skill-passport.session";
const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function readSession(): StoredSession | null {
  try {
    const value = sessionStorage.getItem(storageKey);
    if (!value) return null;
    const parsed: unknown = JSON.parse(value);
    if (
      typeof parsed === "object" &&
      parsed !== null &&
      "access_token" in parsed &&
      typeof parsed.access_token === "string" &&
      "role" in parsed &&
      ["student", "recruiter", "admin", "academician", "institution"].includes(String(parsed.role)) &&
      "email" in parsed &&
      typeof parsed.email === "string"
    ) {
      return parsed as StoredSession;
    }
  } catch {
    sessionStorage.removeItem(storageKey);
  }
  return null;
}

export function AuthProvider({ children }: PropsWithChildren) {
  const [session, updateSession] = useState<StoredSession | null>(readSession);
  const [userProfile, setUserProfile] = useState<AuthenticatedUser | null>(null);
  const [justLoggedIn, setJustLoggedIn] = useState<boolean>(false);

  const accessToken = session?.access_token;

  const refreshUserProfile = useCallback(async () => {
    if (!accessToken) {
      setUserProfile(null);
      return;
    }
    try {
      const me = await api.getMe(accessToken);
      if (me && typeof me === "object" && "email" in me) {
        setUserProfile(me);
      }
    } catch {
      // Keep existing cached profile or email fallback on transient lookup failure
    }
  }, [accessToken]);

  useEffect(() => {
    if (!accessToken) {
      setUserProfile(null);
      return;
    }
    let active = true;
    void api
      .getMe(accessToken)
      .then((me) => {
        if (active && me && typeof me === "object" && "email" in me) {
          setUserProfile(me);
        }
      })
      .catch(() => {
        // Keep email fallback
      });
    return () => {
      active = false;
    };
  }, [accessToken]);

  const setSession = useCallback((next: AuthSession, email: string) => {
    const stored = { ...next, email };
    sessionStorage.setItem(storageKey, JSON.stringify(stored));
    updateSession(stored);
    setJustLoggedIn(true);
  }, []);

  const completePostLoginTransition = useCallback(() => {
    setJustLoggedIn(false);
  }, []);

  const signOut = useCallback(() => {
    sessionStorage.removeItem(storageKey);
    updateSession(null);
    setUserProfile(null);
    setJustLoggedIn(false);
  }, []);

  // Automatically reset session and return to clean login screen if token expires/invalidates
  useEffect(() => {
    if (typeof window === "undefined") return;
    const handleUnauthorized = () => {
      sessionStorage.removeItem(storageKey);
      updateSession(null);
      setUserProfile(null);
      setJustLoggedIn(false);
    };
    window.addEventListener("skill-passport:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("skill-passport:unauthorized", handleUnauthorized);
  }, []);

  const value = useMemo(
    () => ({
      session,
      userProfile,
      setSession,
      setUserProfile,
      refreshUserProfile,
      signOut,
      hasRole: (...roles: Role[]) => session !== null && roles.includes(session.role),
      justLoggedIn,
      completePostLoginTransition,
    }),
    [session, userProfile, setSession, refreshUserProfile, signOut, justLoggedIn, completePostLoginTransition],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used within AuthProvider");
  return value;
}
