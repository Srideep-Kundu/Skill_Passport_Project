import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { PropsWithChildren } from "react";

export type ThemeMode = "dark" | "light";
export type LightBgPreset = "mist" | "flow" | "horizon";
export type LightButtonStyle = "liquid" | "satin";

export const THEME_STORAGE_KEY = "lumina-intel.theme";
export const LIGHT_BG_STORAGE_KEY = "lumina-intel.light-bg";
export const LIGHT_BUTTON_STORAGE_KEY = "lumina-intel.light-button";

interface ThemeContextValue {
  theme: ThemeMode;
  isDarkMode: boolean;
  setTheme: (next: ThemeMode) => void;
  toggleTheme: () => void;
  lightBgPreset: LightBgPreset;
  setLightBgPreset: (next: LightBgPreset) => void;
  lightButtonStyle: LightButtonStyle;
  setLightButtonStyle: (next: LightButtonStyle) => void;
}

const ThemeContext = createContext<ThemeContextValue | undefined>(undefined);

function readInitialTheme(): ThemeMode {
  if (typeof window === "undefined") return "dark";
  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "light" || saved === "dark") {
      return saved;
    }
  } catch {
    // Ignore storage access errors
  }
  const attr = document.documentElement.getAttribute("data-theme");
  return attr === "light" ? "light" : "dark";
}

function readInitialLightBg(): LightBgPreset {
  if (typeof window === "undefined") return "mist";
  try {
    const saved = window.localStorage.getItem(LIGHT_BG_STORAGE_KEY);
    if (saved === "mist" || saved === "flow" || saved === "horizon") {
      return saved;
    }
  } catch {
    // Ignore storage access errors
  }
  return "mist";
}

function readInitialLightButton(): LightButtonStyle {
  if (typeof window === "undefined") return "liquid";
  try {
    const saved = window.localStorage.getItem(LIGHT_BUTTON_STORAGE_KEY);
    if (saved === "liquid" || saved === "satin") {
      return saved;
    }
  } catch {
    // Ignore storage access errors
  }
  return "liquid";
}

function applyThemeToDocument(theme: ThemeMode): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.setAttribute("data-theme", theme);
  root.classList.toggle("dark", theme === "dark");
  root.style.colorScheme = theme;
}

export function ThemeProvider({ children }: PropsWithChildren) {
  const [theme, setThemeState] = useState<ThemeMode>(readInitialTheme);
  const [lightBgPreset, setLightBgPresetState] = useState<LightBgPreset>(readInitialLightBg);
  const [lightButtonStyle, setLightButtonStyleState] =
    useState<LightButtonStyle>(readInitialLightButton);

  useEffect(() => {
    applyThemeToDocument(theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage access errors
    }
  }, [theme]);

  useEffect(() => {
    if (typeof document === "undefined") return;
    document.documentElement.setAttribute("data-preview-bg", lightBgPreset);
    try {
      window.localStorage.setItem(LIGHT_BG_STORAGE_KEY, lightBgPreset);
    } catch {
      // Ignore storage access errors
    }
  }, [lightBgPreset]);

  useEffect(() => {
    if (typeof document === "undefined") return;
    document.documentElement.setAttribute("data-preview-button", lightButtonStyle);
    try {
      window.localStorage.setItem(LIGHT_BUTTON_STORAGE_KEY, lightButtonStyle);
    } catch {
      // Ignore storage access errors
    }
  }, [lightButtonStyle]);

  // Pause non-essential CSS animations when tab is hidden
  useEffect(() => {
    if (typeof document === "undefined") return;
    const syncVisibility = () => {
      document.documentElement.setAttribute(
        "data-page-hidden",
        document.hidden ? "true" : "false",
      );
    };
    syncVisibility();
    document.addEventListener("visibilitychange", syncVisibility);
    return () => document.removeEventListener("visibilitychange", syncVisibility);
  }, []);

  const setTheme = useCallback((next: ThemeMode) => {
    setThemeState(next);
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeState((prev) => (prev === "dark" ? "light" : "dark"));
  }, []);

  const setLightBgPreset = useCallback((next: LightBgPreset) => {
    setLightBgPresetState(next);
  }, []);

  const setLightButtonStyle = useCallback((next: LightButtonStyle) => {
    setLightButtonStyleState(next);
  }, []);

  const value = useMemo(
    () => ({
      theme,
      isDarkMode: theme === "dark",
      setTheme,
      toggleTheme,
      lightBgPreset,
      setLightBgPreset,
      lightButtonStyle,
      setLightButtonStyle,
    }),
    [
      theme,
      setTheme,
      toggleTheme,
      lightBgPreset,
      setLightBgPreset,
      lightButtonStyle,
      setLightButtonStyle,
    ],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    return {
      theme: "dark",
      isDarkMode: true,
      setTheme: () => undefined,
      toggleTheme: () => undefined,
      lightBgPreset: "mist",
      setLightBgPreset: () => undefined,
      lightButtonStyle: "liquid",
      setLightButtonStyle: () => undefined,
    };
  }
  return ctx;
}
