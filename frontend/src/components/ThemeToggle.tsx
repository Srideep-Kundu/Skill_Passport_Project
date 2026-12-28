import { Sun } from "lucide-react";
import { useTheme } from "../theme/ThemeContext";

export function ThemeToggle({ className = "" }: { className?: string }) {
  const { isDarkMode, toggleTheme } = useTheme();

  const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    const doc = document as Document & {
      startViewTransition?: (callback: () => void) => { finished?: Promise<void> };
    };
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    if (!prefersReduced && typeof doc.startViewTransition === "function") {
      const rect = e.currentTarget.getBoundingClientRect();
      const x = rect.left + rect.width / 2;
      const y = rect.top + rect.height / 2;
      const radius = Math.hypot(
        Math.max(x, window.innerWidth - x),
        Math.max(y, window.innerHeight - y)
      );
      const root = document.documentElement;
      root.style.setProperty("--reveal-x", `${x}px`);
      root.style.setProperty("--reveal-y", `${y}px`);
      root.style.setProperty("--reveal-radius", `${radius}px`);
      root.classList.add("radial-theme");
      const transition = doc.startViewTransition(() => {
        toggleTheme();
      });
      transition?.finished?.finally(() => {
        root.classList.remove("radial-theme");
      });
      return;
    }

    toggleTheme();
  };

  if (!isDarkMode) {
    return (
      <button
        type="button"
        onClick={handleClick}
        aria-label="Switch to dark mode"
        title="Switch to dark mode"
        className={`lumina-theme-switch ${className}`}
      >
        <Sun aria-hidden="true" />
      </button>
    );
  }

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-label="Switch to light mode"
      title="Switch to light mode"
      className={`inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors duration-150 cursor-pointer border-[#24150D] bg-[#100905] text-[#A66B46] hover:bg-[#0A0A0A] hover:text-[#E8E6E3] ${className}`}
    >
      <Sun className="h-4 w-4" aria-hidden="true" />
    </button>
  );
}
