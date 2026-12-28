import { useEffect, useRef, useState } from "react";
import { Building2, LogOut, Settings, User } from "lucide-react";
import { resolveApiAssetUrl } from "../../api";
import {
  getRecruiterInitials,
  RECRUITER_PROFILE_MENU_ITEMS,
  type RecruiterProfileRouteId,
} from "../../navigation/recruiterNavigation";

interface RecruiterProfileMenuProps {
  email: string;
  fullName?: string | null;
  companyName?: string | null;
  profilePictureUrl?: string | null;
  role: string;
  activeProfileItemId: RecruiterProfileRouteId | null;
  onSelectItem: (id: RecruiterProfileRouteId) => void;
  onSignOut: () => void;
  signOutLabel: string;
  isDarkMode: boolean;
}

const PROFILE_ITEM_ICONS: Record<RecruiterProfileRouteId, typeof User> = {
  recruiter_profile: User,
  recruiter_organization: Building2,
  recruiter_settings: Settings,
};

export function RecruiterProfileMenu({
  email,
  fullName,
  companyName,
  profilePictureUrl,
  role,
  activeProfileItemId,
  onSelectItem,
  onSignOut,
  signOutLabel,
  isDarkMode,
}: RecruiterProfileMenuProps) {
  const [open, setOpen] = useState(false);
  const [avatarLoadError, setAvatarLoadError] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const displayName = fullName?.trim() || companyName?.trim() || email;
  const initials = getRecruiterInitials(displayName);
  const resolvedAvatarUrl = !avatarLoadError ? resolveApiAssetUrl(profilePictureUrl) : null;
  const isProfileActive = activeProfileItemId !== null;

  useEffect(() => {
    setAvatarLoadError(false);
  }, [profilePictureUrl]);

  useEffect(() => {
    if (!open) return;

    const handlePointerDown = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label="Recruiter profile menu"
        aria-haspopup="menu"
        aria-expanded={open}
        title={`${displayName} (${email})`}
        className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border overflow-hidden text-xs font-bold tracking-wider transition-all cursor-pointer ${
          isProfileActive || open
            ? isDarkMode
              ? "border-[#A66B46] bg-[#000000] text-[#E8E6E3] ring-2 ring-[#A66B46]/35"
              : "border-[#2B1A14] bg-[#2B1A14] text-[#FFFFFF] ring-2 ring-[#2B1A14]/25"
            : isDarkMode
            ? "border-[#63331C] bg-[#100905] text-[#E8E6E3] hover:border-[#A66B46] hover:bg-[#000000]"
            : "border-[#955025]/60 bg-[#FFFFFF]/90 text-[#2B1A14] hover:bg-[#F8F3EE]"
        }`}
      >
        {resolvedAvatarUrl ? (
          <img
            src={resolvedAvatarUrl}
            alt={displayName}
            onError={() => setAvatarLoadError(true)}
            className="h-full w-full object-cover"
          />
        ) : (
          <span aria-hidden="true">{initials}</span>
        )}
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Recruiter profile options"
          className={`lumina-elevated absolute right-0 mt-2 w-60 rounded-xl border p-1.5 z-50 ${
            isDarkMode
              ? "border-[#303030] bg-[#050505] text-[#E8E6E3]"
              : "border-[#D8C6B9] bg-[#FFFFFF] text-[#2B1A14]"
          }`}
        >
          <div className="px-3 py-2 border-b border-[var(--border)] mb-1">
            <div className="text-xs font-semibold text-[var(--text-primary)] truncate" title={displayName}>
              {displayName}
            </div>
            {companyName?.trim() && fullName?.trim() && (
              <div className="text-[11px] text-[var(--text-secondary)] truncate" title={companyName}>
                {companyName}
              </div>
            )}
            <div className="text-[11px] text-[var(--text-secondary)] truncate" title={email}>
              {email}
            </div>
            <div className="font-mono text-[10px] uppercase tracking-wider text-[var(--accent-light)] mt-0.5">
              {role}
            </div>
          </div>

          <div className="space-y-0.5">
            {RECRUITER_PROFILE_MENU_ITEMS.map((item) => {
              const Icon = PROFILE_ITEM_ICONS[item.id];
              const isSelected = activeProfileItemId === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    onSelectItem(item.id);
                    setOpen(false);
                  }}
                  className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-left transition-colors cursor-pointer ${
                    isSelected
                      ? isDarkMode
                        ? "bg-[#100905] text-[#E8E6E3] border border-[#63331C] font-semibold"
                        : "bg-[#F7F0E9] text-[#2B1A14] font-semibold"
                      : isDarkMode
                      ? "text-[#C8C4C0] hover:bg-[#0A0A0A] hover:text-[#E8E6E3]"
                      : "text-[#2B1A14] hover:bg-[#F8F3EE]"
                  }`}
                >
                  <Icon
                    className={`h-3.5 w-3.5 shrink-0 ${
                      isDarkMode ? "text-[#A66B46]" : "text-[#955025]"
                    }`}
                    aria-hidden="true"
                  />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>

          <div className="mt-1.5 pt-1.5 border-t border-[var(--border)]">
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                onSignOut();
              }}
              className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium text-left transition-colors cursor-pointer ${
                isDarkMode
                  ? "text-[#F87171] hover:bg-[#0A0A0A]"
                  : "text-[#B91C1C] hover:bg-[#F8F3EE]"
              }`}
            >
              <LogOut className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{signOutLabel}</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
