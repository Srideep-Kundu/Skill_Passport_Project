import { motion, useReducedMotion } from "framer-motion";
import { useSlidingNav } from "./useSlidingNav";

export interface SecondaryNavTab {
  id: string;
  label: string;
}

interface SecondaryNavigationBarProps {
  tabs: readonly SecondaryNavTab[];
  activeTabId: string | null;
  onSelect: (id: string) => void;
  isDarkMode: boolean;
  ariaLabel?: string;
  layoutGroupId?: string;
  embedded?: boolean;
  className?: string;
}

export function SecondaryNavigationBar({
  tabs,
  activeTabId,
  onSelect,
  isDarkMode,
  ariaLabel = "Secondary section navigation",
  layoutGroupId = "secondary-nav-underline",
  embedded = false,
  className = "",
}: SecondaryNavigationBarProps) {
  const prefersReduced = useReducedMotion();

  // In Light Mode, match the reference HTML presentation exactly:
  // Upskill shows the 4 reference tabs (underlying Soft Skills route/component preserved).
  const visibleTabs = !isDarkMode
    ? tabs.filter((tab) => tab.id !== "upskill_soft_skills")
    : tabs;

  const itemsKey = visibleTabs.map((t) => t.id).join("|");
  const { navRef, sliderRef } = useSlidingNav(activeTabId, !isDarkMode, itemsKey);

  if (visibleTabs.length === 0) return null;

  if (!isDarkMode) {
    return (
      <div
        className={`w-full flex justify-center items-center ${
          embedded ? "py-2" : "pt-1 pb-3 px-4"
        } bg-transparent ${className}`}
      >
        <nav
          ref={navRef}
          aria-label={ariaLabel}
          className="reference-secondary-nav motion-nav overflow-x-auto no-scrollbar"
        >
          <span ref={sliderRef} className="nav-slider" aria-hidden="true" />
          {visibleTabs.map((tab) => {
            const isActive = activeTabId === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => onSelect(tab.id)}
                aria-current={isActive ? "page" : undefined}
                className={isActive ? "active" : undefined}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>
      </div>
    );
  }

  return (
    <div
      className={`w-full ${
        embedded ? "bg-transparent" : "bg-[var(--bg2)]"
      } border-b border-[var(--border)] transition-colors ${className}`}
    >
      <div className={embedded ? "px-5 sm:px-7" : "max-w-7xl mx-auto px-4 sm:px-6 lg:px-8"}>
        <nav
          aria-label={ariaLabel}
          className="flex items-center gap-5 sm:gap-7 overflow-x-auto no-scrollbar"
        >
          {visibleTabs.map((tab) => {
            const isActive = activeTabId === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => onSelect(tab.id)}
                aria-current={isActive ? "page" : undefined}
                className={`relative shrink-0 py-3 text-[13.5px] tracking-wide whitespace-nowrap transition-colors duration-150 cursor-pointer ${
                  isActive
                    ? "text-[#E8E6E3] font-semibold"
                    : "text-[#969696] hover:text-[#E8E6E3] font-medium"
                }`}
              >
                <span>{tab.label}</span>
                {isActive &&
                  (prefersReduced ? (
                    <span
                      aria-hidden="true"
                      className="absolute bottom-0 left-0 right-0 h-[2.5px] rounded-full bg-[#A66B46]"
                    />
                  ) : (
                    <motion.span
                      layoutId={layoutGroupId}
                      aria-hidden="true"
                      transition={{ duration: 0.2, ease: "easeOut" }}
                      className="absolute bottom-0 left-0 right-0 h-[2.5px] rounded-full bg-[#A66B46]"
                    />
                  ))}
              </button>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
