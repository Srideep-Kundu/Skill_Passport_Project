import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GoogleOAuthProvider } from "@react-oauth/google";
import { AuthProvider } from "../auth/AuthContext";
import { LandingPage } from "../pages/LandingPage";
import { AuthPage } from "../pages/AuthPage";
import { ThemeProvider } from "./ThemeContext";

vi.mock("../components/ui/LiquidEmberCanvas", () => ({
  LiquidEmberCanvas: () => null,
}));

function renderWithProviders(ui: React.ReactElement) {
  return render(
    <GoogleOAuthProvider clientId="test-client-id">
      <ThemeProvider>
        <AuthProvider>{ui}</AuthProvider>
      </ThemeProvider>
    </GoogleOAuthProvider>,
  );
}

describe("Unified template parity between Light and Dark themes", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
    document.documentElement.classList.remove("dark");
  });

  it("renders identical landing structure, heading, and CTAs across both themes without remounting", () => {
    renderWithProviders(<LandingPage />);

    const getSnapshot = () => ({
      h1: screen.getByRole("heading", { level: 1 }).textContent,
      cta: screen.getByRole("button", { name: /build your skill passport/i }).textContent,
      explore: screen.getByRole("button", { name: /explore lumina intel/i }).textContent,
      getStarted: screen.getByRole("button", { name: /get started/i }).textContent,
      signIn: screen.getByRole("button", { name: /^sign in$/i }).textContent,
    });

    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    const darkSnapshot = getSnapshot();
    const h1Node = screen.getByRole("heading", { level: 1 });

    fireEvent.click(screen.getByRole("button", { name: /switch to light mode/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");

    const lightSnapshot = getSnapshot();
    expect(lightSnapshot).toEqual(darkSnapshot);
    expect(screen.getByRole("heading", { level: 1 })).toBe(h1Node);
  });

  it("preserves AuthPage mode, selected role, and typed credentials when toggling themes", () => {
    renderWithProviders(<AuthPage isModal initialMode="register" initialRole="student" />);

    const recruiterBtn = screen.getByRole("button", { name: /^recruiter$/i });
    fireEvent.click(recruiterBtn);
    expect(recruiterBtn).toHaveAttribute("aria-pressed", "true");

    const nameInput = screen.getByLabelText(/full name/i) as HTMLInputElement;
    const emailInput = document.getElementById("light-email-up") as HTMLInputElement;
    const pwdInput = document.getElementById("light-pwd-up") as HTMLInputElement;

    fireEvent.change(nameInput, { target: { value: "Maya Rivera" } });
    fireEvent.change(emailInput, { target: { value: "maya@technova.dev" } });
    fireEvent.change(pwdInput, { target: { value: "SecretPass99!" } });

    // Switch dark -> light -> dark without remounting
    fireEvent.click(screen.getByRole("button", { name: /switch to light mode/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(screen.getByRole("button", { name: /^recruiter$/i })).toHaveAttribute("aria-pressed", "true");
    expect((screen.getByLabelText(/full name/i) as HTMLInputElement).value).toBe("Maya Rivera");
    expect((document.getElementById("light-email-up") as HTMLInputElement).value).toBe("maya@technova.dev");
    expect((document.getElementById("light-pwd-up") as HTMLInputElement).value).toBe("SecretPass99!");

    fireEvent.click(screen.getByRole("button", { name: /switch to dark mode/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(document.getElementById("light-email-up")).toBe(emailInput);
    expect(emailInput.value).toBe("maya@technova.dev");
  });

  it("hides Google and GitHub OAuth only for Institution role in both themes", () => {
    renderWithProviders(<AuthPage isModal initialMode="register" initialRole="student" />);

    expect(screen.getAllByRole("button", { name: /github/i }).length).toBeGreaterThanOrEqual(2);
    fireEvent.click(screen.getByRole("button", { name: /^institution$/i }));
    // Only the sign-in pane retains GitHub; create-account pane hides it
    expect(screen.getAllByRole("button", { name: /github/i }).length).toBe(1);

    fireEvent.click(screen.getByRole("button", { name: /switch to light mode/i }));
    expect(screen.getAllByRole("button", { name: /github/i }).length).toBe(1);
  });
});
