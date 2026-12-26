import { Moon, Sun } from "lucide-react";
import { useTheme } from "../theme/ThemeContext";

export function ThemeToggle({ className = "" }: { className?: string }) {
  const { isDarkMode, toggleTheme } = useTheme();

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={isDarkMode ? "Switch to light mode" : "Switch to dark mode"}
      title={isDarkMode ? "Switch to light mode" : "Switch to dark mode"}
      className={`inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors duration-150 cursor-pointer ${
        isDarkMode
          ? "border-[#24150D] bg-[#100905] text-[#A66B46] hover:bg-[#0A0A0A] hover:text-[#E8E6E3]"
          : "border-[#955025]/40 bg-[#FFFFFF]/90 text-[#2B1A14] hover:bg-[#F8F3EE]"
      } ${className}`}
    >
      {isDarkMode ? (
        <Sun className="h-4 w-4" aria-hidden="true" />
      ) : (
        <Moon className="h-4 w-4" aria-hidden="true" />
      )}
    </button>
  );
}
