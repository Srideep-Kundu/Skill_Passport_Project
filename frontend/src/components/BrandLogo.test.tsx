import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { THEME_STORAGE_KEY, ThemeProvider, useTheme } from "../theme/ThemeContext";
import { BrandLogo, DARK_MODE_LOGO_SRC, LIGHT_MODE_LOGO_SRC } from "./BrandLogo";

function LogoWithToggle() {
  const { theme, toggleTheme } = useTheme();
  return (
    <div>
      <BrandLogo />
      <button type="button" onClick={toggleTheme}>
        Toggle ({theme})
      </button>
    </div>
  );
}

describe("BrandLogo", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.setAttribute("data-theme", "dark");
    document.documentElement.classList.add("dark");
  });

  it("shows only the accessible geometric logo artwork without a wordmark", () => {
    const { container } = render(<BrandLogo />);
    expect(screen.queryByText("Lumina Intel")).not.toBeInTheDocument();
    expect(container.querySelector("img")).toHaveAttribute("src", DARK_MODE_LOGO_SRC);
    expect(screen.getByRole("img", { name: "Lumina Intel" })).toBeInTheDocument();
  });

  it("preserves accessible branding when custom styling is supplied", () => {
    render(<BrandLogo className="rounded-full" />);
    expect(screen.getByRole("img", { name: "Lumina Intel" })).toHaveClass("rounded-full");
    expect(screen.getByRole("img", { name: "Lumina Intel" })).toHaveClass("bg-transparent");
    expect(screen.getByRole("img", { name: "Lumina Intel" })).toBeInTheDocument();
    expect(screen.queryByText("Lumina Intel")).not.toBeInTheDocument();
  });

  it("switches dynamically between dark and light mode logos using ThemeContext", () => {
    render(
      <ThemeProvider>
        <LogoWithToggle />
      </ThemeProvider>,
    );
    const img = screen.getByRole("img", { name: "Lumina Intel" });
    expect(img).toHaveAttribute("src", DARK_MODE_LOGO_SRC);

    fireEvent.click(screen.getByRole("button", { name: /Toggle \(dark\)/ }));
    expect(img).toHaveAttribute("src", LIGHT_MODE_LOGO_SRC);
    expect(img).toHaveClass("h-10", "w-10", "object-contain", "bg-transparent");

    fireEvent.click(screen.getByRole("button", { name: /Toggle \(light\)/ }));
    expect(img).toHaveAttribute("src", DARK_MODE_LOGO_SRC);
  });

  it("renders the light-mode logo immediately on load from saved theme preference", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "light");
    render(
      <ThemeProvider>
        <BrandLogo />
      </ThemeProvider>,
    );
    expect(screen.getByRole("img", { name: "Lumina Intel" })).toHaveAttribute(
      "src",
      LIGHT_MODE_LOGO_SRC,
    );
  });
});
