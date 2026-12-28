import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { LightAppearanceSettings } from "../components/LightAppearanceSettings";
import { ThemeToggle } from "../components/ThemeToggle";
import {
  LIGHT_BG_STORAGE_KEY,
  LIGHT_BUTTON_STORAGE_KEY,
  THEME_STORAGE_KEY,
  ThemeProvider,
  useTheme,
} from "./ThemeContext";

function ThemeProbe() {
  const { theme, isDarkMode, lightBgPreset, lightButtonStyle } = useTheme();
  return (
    <div>
      <span data-testid="theme-value">{theme}</span>
      <span data-testid="is-dark">{String(isDarkMode)}</span>
      <span data-testid="bg-preset">{lightBgPreset}</span>
      <span data-testid="btn-style">{lightButtonStyle}</span>
      <ThemeToggle />
      <LightAppearanceSettings />
    </div>
  );
}

describe("ThemeProvider, ThemeToggle, and LightAppearanceSettings", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
    document.documentElement.removeAttribute("data-preview-bg");
    document.documentElement.removeAttribute("data-preview-button");
    document.documentElement.classList.remove("dark");
  });

  it("defaults to dark theme with mist/liquid light presets and persists toggles", () => {
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>,
    );

    expect(screen.getByTestId("theme-value")).toHaveTextContent("dark");
    expect(screen.getByTestId("is-dark")).toHaveTextContent("true");
    expect(screen.getByTestId("bg-preset")).toHaveTextContent("mist");
    expect(screen.getByTestId("btn-style")).toHaveTextContent("liquid");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");

    fireEvent.click(screen.getByRole("button", { name: /switch to light mode/i }));

    expect(screen.getByTestId("theme-value")).toHaveTextContent("light");
    expect(screen.getByTestId("is-dark")).toHaveTextContent("false");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");

    fireEvent.click(screen.getByRole("radio", { name: /Lagoon Flow/i }));
    expect(document.documentElement.getAttribute("data-preview-bg")).toBe("flow");
    expect(window.localStorage.getItem(LIGHT_BG_STORAGE_KEY)).toBe("flow");

    fireEvent.click(screen.getByRole("radio", { name: /Sea Glass Satin/i }));
    expect(document.documentElement.getAttribute("data-preview-button")).toBe("satin");
    expect(window.localStorage.getItem(LIGHT_BUTTON_STORAGE_KEY)).toBe("satin");

    fireEvent.click(screen.getByRole("button", { name: /switch to dark mode/i }));
    expect(screen.getByTestId("theme-value")).toHaveTextContent("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("restores persisted light theme and appearance preferences on initial mount", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "light");
    window.localStorage.setItem(LIGHT_BG_STORAGE_KEY, "horizon");
    window.localStorage.setItem(LIGHT_BUTTON_STORAGE_KEY, "satin");

    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>,
    );

    expect(screen.getByTestId("theme-value")).toHaveTextContent("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(document.documentElement.getAttribute("data-preview-bg")).toBe("horizon");
    expect(document.documentElement.getAttribute("data-preview-button")).toBe("satin");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });

  it("handles invalid stored preference safely by defaulting to dark", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "invalid-value");
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>,
    );
    expect(screen.getByTestId("theme-value")).toHaveTextContent("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(document.documentElement.style.colorScheme).toBe("dark");
  });

  it("falls back cleanly when startViewTransition is unsupported or fails", () => {
    const doc = document as Document & { startViewTransition?: () => never };
    const prev = doc.startViewTransition;
    doc.startViewTransition = () => {
      throw new Error("Transition unsupported");
    };
    try {
      render(
        <ThemeProvider>
          <ThemeProbe />
        </ThemeProvider>,
      );
      const toggle = screen.getByRole("button", { name: /switch to light mode/i });
      expect(toggle).toHaveAttribute("aria-pressed", "true");
      fireEvent.click(toggle);
      expect(screen.getByTestId("theme-value")).toHaveTextContent("light");
      expect(document.documentElement.classList.contains("radial-theme")).toBe(false);
    } finally {
      doc.startViewTransition = prev;
    }
  });
});
