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
  isDarkMode?: boolean;
  ariaLabel?: string;
  className?: string;
}

export function PrimaryNavigationBar({
  items,
  activeId,
  onSelect,
  ariaLabel = "Primary navigation",
  className = "",
}: PrimaryNavigationBarProps) {
  const itemsKey = items.map((i) => i.id).join("|");
  const { navRef, sliderRef } = useSlidingNav(activeId, true, itemsKey);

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
