import { useRef } from "react";
import { flushSync } from "react-dom";
import { Sun } from "lucide-react";
import { useTheme } from "../theme/ThemeContext";

const THEME_STARS = [
  { x: "12%", y: "24%" },
  { x: "52%", y: "4%" },
  { x: "83%", y: "18%" },
  { x: "96%", y: "57%" },
  { x: "72%", y: "91%" },
  { x: "24%", y: "85%" },
  { x: "4%", y: "62%" },
] as const;

export function ThemeToggle({ className = "" }: { className?: string }) {
  const { isDarkMode, toggleTheme } = useTheme();
  const busyRef = useRef(false);

  const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    if (busyRef.current) return;

    const doc = document as Document & {
      startViewTransition?: (callback: () => void) => { finished?: Promise<void> };
    };
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    if (!prefersReduced && typeof doc.startViewTransition === "function") {
      const rect = e.currentTarget.getBoundingClientRect();
      // Mouse click uses click coordinates; keyboard activation uses toggle center
      const x = e.detail ? e.clientX : rect.left + rect.width / 2;
      const y = e.detail ? e.clientY : rect.top + rect.height / 2;
      const radius =
        Math.hypot(
          Math.max(x, window.innerWidth - x),
          Math.max(y, window.innerHeight - y)
        ) + 2;
      const root = document.documentElement;
      busyRef.current = true;
      root.style.setProperty("--reveal-x", `${x}px`);
      root.style.setProperty("--reveal-y", `${y}px`);
      root.style.setProperty("--reveal-radius", `${radius}px`);
      root.classList.add("radial-theme");
      e.currentTarget.style.viewTransitionName = "appearance-toggle";

      const targetBtn = e.currentTarget;
      let committed = false;
      try {
        const transition = doc.startViewTransition(() => {
          committed = true;
          flushSync(() => {
            toggleTheme();
          });
        });
        Promise.resolve(transition?.finished)
          .catch(() => {
            if (!committed) toggleTheme();
          })
          .finally(() => {
            root.classList.remove("radial-theme");
            targetBtn.style.viewTransitionName = "";
            busyRef.current = false;
          });
      } catch {
        if (!committed) toggleTheme();
        root.classList.remove("radial-theme");
        targetBtn.style.viewTransitionName = "";
        busyRef.current = false;
      }
      return;
    }

    toggleTheme();
  };

  if (!isDarkMode) {
    return (
      <button
        type="button"
        onClick={handleClick}
        aria-pressed="false"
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
      aria-pressed="true"
      aria-label="Switch to light mode"
      title="Switch to light mode"
      className={`lumina-theme-switch-dark ${className}`}
    >
      <svg className="moon" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M20.9 13.3A9 9 0 0 1 10.7 3.1 9 9 0 1 0 20.9 13.3Z" />
      </svg>
      <span className="theme-stars" aria-hidden="true">
        {THEME_STARS.map((s) => (
          <i
            key={`${s.x}-${s.y}`}
            style={{ "--x": s.x, "--y": s.y } as React.CSSProperties}
          />
        ))}
      </span>
    </button>
  );
}
