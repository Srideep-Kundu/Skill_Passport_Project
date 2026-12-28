import type { ReactNode } from "react";
import { useSlidingNav } from "./useSlidingNav";

export interface PrimaryNavItem {
  id: string;
  label: string;
  icon?: ReactNode;
}

interface PrimaryNavigationBarProps {
  items: readonly PrimaryNavItem[];
  activeId: string | null;
  onSelect: (id: string) => void;
  isDarkMode: boolean;
  ariaLabel?: string;
  className?: string;
}

export function PrimaryNavigationBar({
  items,
  activeId,
  onSelect,
  isDarkMode,
  ariaLabel = "Primary navigation",
  className = "",
}: PrimaryNavigationBarProps) {
  const itemsKey = items.map((i) => i.id).join("|");
  const { navRef, sliderRef } = useSlidingNav(activeId, !isDarkMode, itemsKey);

  if (!isDarkMode) {
    return (
      <nav
        ref={navRef}
        aria-label={ariaLabel}
        className={`reference-primary-nav motion-nav overflow-x-auto no-scrollbar ${className}`}
      >
        <span ref={sliderRef} className="nav-slider" aria-hidden="true" />
        {items.map((item) => {
          const isActive = activeId === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelect(item.id)}
              aria-current={isActive ? "page" : undefined}
              className={isActive ? "active" : undefined}
            >
              {item.icon && <span className="shrink-0 mr-1.5 inline-flex align-middle">{item.icon}</span>}
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>
    );
  }

  return (
    <nav
      aria-label={ariaLabel}
      className={`flex items-center justify-center gap-1 lg:gap-2 overflow-x-auto no-scrollbar ${className}`}
    >
      {items.map((item) => {
        const isActive = activeId === item.id;
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => onSelect(item.id)}
            aria-current={isActive ? "page" : undefined}
            className={`inline-flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-1.5 text-[13.5px] font-medium whitespace-nowrap transition-colors duration-150 cursor-pointer ${
              isActive
                ? "nav-tab-active bg-[#000000] border border-[#63331C] text-[#E8E6E3] font-semibold"
                : "border border-transparent text-[#C8C4C0] hover:bg-black/25 hover:text-[#E8E6E3]"
            }`}
          >
            {item.icon && (
              <span className={`shrink-0 ${isActive ? "text-[#E8E6E3]" : "text-[#A6A6A6]"}`}>
                {item.icon}
              </span>
            )}
            <span>{item.label}</span>
          </button>
        );
      })}
    </nav>
  );
}
