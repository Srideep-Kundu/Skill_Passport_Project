import { useSlidingNav } from "./useSlidingNav";

export interface SecondaryNavTab {
  id: string;
  label: string;
}

interface SecondaryNavigationBarProps {
  tabs: readonly SecondaryNavTab[];
  activeTabId: string | null;
  onSelect: (id: string) => void;
  isDarkMode?: boolean;
  ariaLabel?: string;
  layoutGroupId?: string;
  embedded?: boolean;
  className?: string;
}

export function SecondaryNavigationBar({
  tabs,
  activeTabId,
  onSelect,
  ariaLabel = "Secondary section navigation",
  embedded = false,
  className = "",
}: SecondaryNavigationBarProps) {
  // Match the single unified template across both Light and Dark themes:
  // Upskill shows the 4 reference tabs (underlying Soft Skills route/component preserved).
  const visibleTabs = tabs.filter((tab) => tab.id !== "upskill_soft_skills");

  const itemsKey = visibleTabs.map((t) => t.id).join("|");
  const { navRef, sliderRef } = useSlidingNav(activeTabId, true, itemsKey);

  if (visibleTabs.length === 0) return null;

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
