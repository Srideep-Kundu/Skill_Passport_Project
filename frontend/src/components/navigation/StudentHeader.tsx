import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { LogOut, Menu, Search, X } from "lucide-react";
import { ThemeToggle } from "../ThemeToggle";
import { getBrandLogoSrc } from "../BrandLogo";
import {
  getPrimaryCategoryConfig,
  getStudentRouteMeta,
  STUDENT_PRIMARY_CATEGORIES,
  STUDENT_PROFILE_MENU_ITEMS,
  type StudentPrimaryCategoryId,
  type StudentProfileRouteId,
  type StudentRouteId,
} from "../../navigation/studentNavigation";
import { PrimaryNavigationBar } from "./PrimaryNavigationBar";
import { StudentProfileMenu } from "./StudentProfileMenu";
import { SocialNotificationsBell } from "../social/SocialNotificationsBell";
import { resolveStudentRouteFromPath } from "../../navigation/studentNavigation";

interface StudentHeaderProps {
  email: string;
  fullName?: string | null;
  profilePictureUrl?: string | null;
  role: string;
  token?: string;
  activeRoute: StudentRouteId;
  activeProfileModalSection?: StudentProfileRouteId | null;
  onNavigate: (routeId: StudentRouteId) => void;
  onOpenProfileModal: (section: StudentProfileRouteId) => void;
  onSignOut: () => void;
  signOutLabel: string;
  isDarkMode: boolean;
}

export function StudentHeader({
  email,
  fullName,
  profilePictureUrl,
  role,
  token,
  activeRoute,
  activeProfileModalSection = null,
  onNavigate,
  onOpenProfileModal,
  onSignOut,
  signOutLabel,
  isDarkMode,
}: StudentHeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  useEffect(() => {
    if (!searchOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSearchOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [searchOpen]);

  const searchItems = useMemo(() => {
    const items: { id: string; label: string; group: string; kind: "route" | "profile" }[] = [];
    for (const cat of STUDENT_PRIMARY_CATEGORIES) {
      if (cat.secondaryTabs.length === 0) {
        items.push({ id: cat.defaultRouteId, label: cat.label, group: "Portal", kind: "route" });
      } else {
        for (const sub of cat.secondaryTabs) {
          if (!isDarkMode && sub.id === "upskill_soft_skills") continue;
          items.push({ id: sub.id, label: sub.label, group: cat.label, kind: "route" });
        }
      }
    }
    for (const prof of STUDENT_PROFILE_MENU_ITEMS) {
      items.push({ id: prof.id, label: prof.label, group: "Account", kind: "profile" });
    }
    const q = searchQuery.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (item) =>
        item.label.toLowerCase().includes(q) || item.group.toLowerCase().includes(q)
    );
  }, [isDarkMode, searchQuery]);

  const routeMeta = getStudentRouteMeta(activeRoute);
  const displayName = fullName?.trim() || email;

  const handleSelectCategory = (categoryId: string) => {
    const category = getPrimaryCategoryConfig(categoryId as StudentPrimaryCategoryId);
    if (!category) return;
    onNavigate(category.defaultRouteId);
    setMobileMenuOpen(false);
  };

  const handleSelectSecondaryTab = (tabId: string) => {
    onNavigate(tabId as StudentRouteId);
    setMobileMenuOpen(false);
  };

  return (
    <header
      style={isDarkMode ? { background: "var(--bg1)" } : undefined}
      className={`sticky top-0 z-40 w-full transition-colors ${
        isDarkMode
          ? "lumina-header border-b border-[#63331C] text-[#E8E6E3]"
          : "bg-transparent backdrop-blur-md text-[#181818]"
      }`}
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Primary Navigation Row: Brand Left, Distributed Primary Tabs Center, Theme Toggle & Profile Avatar+Name Right */}
        <div className="flex items-center justify-between gap-4 py-3">
          <div className="flex items-center gap-3 min-w-0 shrink-0">
            <a
              href="/overview"
              onClick={(e) => {
                e.preventDefault();
                onNavigate("overview");
                setMobileMenuOpen(false);
              }}
              className="flex items-center gap-2.5 min-w-0 shrink-0"
            >
              <div
                className={`h-9 w-9 shrink-0 flex items-center justify-center p-0.5 overflow-hidden ${
                  isDarkMode
                    ? "rounded-full border bg-[#100905] border-[#24150D]"
                    : "bg-transparent"
                }`}
              >
                <img
                  src={getBrandLogoSrc(isDarkMode)}
                  alt="Lumina Intel Logo"
                  className="h-full w-full object-contain bg-transparent"
                />
              </div>
              <div className="leading-tight">
                <span
                  className={`text-[15px] font-extrabold tracking-tight block ${
                    isDarkMode ? "text-[#E8E6E3]" : "text-[#2B1A14]"
                  }`}
                >
                  LUMINA INTEL
                </span>
                <span
                  className={`text-[10px] font-mono uppercase tracking-widest font-semibold block ${
                    isDarkMode ? "text-[#C8C4C0]" : "text-[#2B1A14]"
                  }`}
                >
                  {role}
                </span>
              </div>
            </a>
          </div>

          {/* Primary Navigation Items (Desktop & Tablet) */}
          <div className="hidden md:flex flex-1 justify-center min-w-0 px-2">
            <PrimaryNavigationBar
              items={STUDENT_PRIMARY_CATEGORIES}
              activeId={routeMeta.primaryCategoryId}
              onSelect={handleSelectCategory}
              isDarkMode={isDarkMode}
              ariaLabel="Primary student navigation"
            />
          </div>

          {/* Right Controls: Search (Light) / Notifications (Dark), Greeting, Theme Toggle & Standalone Circular Profile Avatar */}
          <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
            {!isDarkMode ? (
              <button
                type="button"
                onClick={() => {
                  setSearchQuery("");
                  setSearchOpen(true);
                }}
                aria-label="Quick search"
                title="Quick search"
                className="inline-flex h-[42px] w-[42px] items-center justify-center rounded-full bg-[#FFFFFF] text-[#181818] shadow-[0_5px_18px_rgba(0,0,0,0.06)] hover:bg-[#E1EEEA] transition-colors cursor-pointer border-0 shrink-0"
              >
                <Search className="h-[18px] w-[18px]" aria-hidden="true" />
              </button>
            ) : (
              token && (
                <SocialNotificationsBell
                  token={token}
                  isDarkMode={isDarkMode}
                  onNavigatePath={(path) => onNavigate(resolveStudentRouteFromPath(path).routeId)}
                />
              )
            )}

            <span
              className={`hidden sm:inline max-w-[180px] truncate text-[13px] font-semibold ${
                isDarkMode ? "text-[#E8E6E3]" : "text-[#2B1A14]"
              }`}
              title={`Hi, ${displayName}`}
            >
              Hi, {displayName}
            </span>

            <ThemeToggle />

            <StudentProfileMenu
              email={email}
              fullName={fullName}
              profilePictureUrl={profilePictureUrl}
              role={role}
              activeProfileItemId={activeProfileModalSection ?? routeMeta.profileItemId}
              onSelectItem={(id) => {
                onOpenProfileModal(id);
                setMobileMenuOpen(false);
              }}
              onSignOut={onSignOut}
              signOutLabel={signOutLabel}
              isDarkMode={isDarkMode}
            />

            {/* Mobile Menu Toggle */}
            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={mobileMenuOpen}
              className={`md:hidden inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors cursor-pointer ${
                isDarkMode
                  ? "border-[#303030] bg-[#050505] text-[#E8E6E3] hover:bg-[#0A0A0A]"
                  : "border-[#955025]/40 bg-[#FFFFFF]/90 text-[#2B1A14] hover:bg-[#F8F3EE]"
              }`}
            >
              {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Mobile Navigation Drawer */}
        {mobileMenuOpen && (
          <div
            className={`md:hidden border-t py-3 space-y-3 ${
              isDarkMode
                ? "border-[#63331C] bg-[#050505] rounded-b-xl px-2 mb-2"
                : "border-[#955025]/40 bg-[#FFFFFF] rounded-b-xl px-2 mb-2"
            }`}
          >
            <div className="space-y-1 max-h-[60vh] overflow-y-auto">
              {STUDENT_PRIMARY_CATEGORIES.map((category) => {
                const isCatActive = routeMeta.primaryCategoryId === category.id;
                return (
                  <div key={category.id} className="space-y-1">
                    <button
                      type="button"
                      onClick={() => handleSelectCategory(category.id)}
                      aria-current={isCatActive && category.secondaryTabs.length === 0 ? "page" : undefined}
                      className={`w-full flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium text-left transition-colors cursor-pointer ${
                        isCatActive
                          ? isDarkMode
                            ? "nav-tab-active bg-[#000000] border border-[#63331C] text-[#E8E6E3] font-semibold"
                            : "nav-tab-active bg-[#2B1A14] text-[#FFFFFF] font-semibold"
                          : isDarkMode
                          ? "text-[#C8C4C0] hover:bg-[#0A0A0A] hover:text-[#E8E6E3]"
                          : "text-[#2B1A14] hover:bg-[#F8F3EE]"
                      }`}
                    >
                      <span>{category.label}</span>
                    </button>

                    {isCatActive && category.secondaryTabs.length > 0 && (
                      <div className="pl-3 space-y-1 border-l border-[var(--border)] ml-3">
                        {category.secondaryTabs.map((sub) => {
                          const isSubActive = routeMeta.secondaryTabId === sub.id;
                          return (
                            <button
                              key={sub.id}
                              type="button"
                              onClick={() => handleSelectSecondaryTab(sub.id)}
                              aria-current={isSubActive ? "page" : undefined}
                              className={`w-full flex items-center rounded-lg px-3 py-1.5 text-xs text-left transition-colors cursor-pointer ${
                                isSubActive
                                  ? isDarkMode
                                    ? "text-[#A66B46] bg-[#100905] font-semibold"
                                    : "text-[#955025] bg-[#F7F0E9] font-semibold"
                                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                              }`}
                            >
                              {sub.label}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}

              <div className="pt-2 mt-2 border-t border-[var(--border)] space-y-1">
                <div className="px-3 py-1 font-mono text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                  Account
                </div>
                {STUDENT_PROFILE_MENU_ITEMS.map((item) => {
                  const isSelected = (activeProfileModalSection ?? routeMeta.profileItemId) === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        onOpenProfileModal(item.id);
                        setMobileMenuOpen(false);
                      }}
                      className={`w-full flex items-center rounded-lg px-3 py-1.5 text-xs text-left transition-colors cursor-pointer ${
                        isSelected
                          ? isDarkMode
                            ? "text-[#A66B46] bg-[#100905] font-semibold"
                            : "text-[#955025] bg-[#F7F0E9] font-semibold"
                          : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      {item.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 pt-2 border-t border-[var(--border)]">
              <div className="min-w-0">
                <div className="text-xs font-semibold text-[var(--text-primary)] truncate">{displayName}</div>
                <div className="font-mono text-[10px] uppercase text-[var(--accent-light)]">{role}</div>
              </div>
              <button
                type="button"
                onClick={onSignOut}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--error)] cursor-pointer"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>{signOutLabel}</span>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Quick Search / Jump Modal (Light Mode, portaled to body for crisp full-viewport backdrop) */}
      {searchOpen && !isDarkMode && typeof document !== "undefined" && createPortal(
        <div
          className="fixed inset-0 z-[10050] flex items-start justify-center pt-[12vh] px-4 bg-[#181818]/30 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label="Quick search"
          onClick={() => setSearchOpen(false)}
        >
          <div
            style={{ backgroundColor: "#FEFEFC" }}
            className="w-full max-w-[520px] rounded-[22px] border border-[#CDDED9] shadow-[0_24px_60px_rgba(3,104,115,0.18)] overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center gap-3 px-4 py-3.5 border-b border-[#CDDED9]">
              <Search className="h-4 w-4 text-[#036873] shrink-0" aria-hidden="true" />
              <input
                autoFocus
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Jump to a page, tool, or account section..."
                className="flex-1 bg-transparent! border-0! shadow-none! p-0 text-[14.5px] text-[#181818] placeholder:text-[#686866] focus:outline-none!"
              />
              <button
                type="button"
                onClick={() => setSearchOpen(false)}
                aria-label="Close quick search"
                className="h-7 w-7 rounded-full grid place-items-center text-[#686866] hover:bg-[#E1EEEA] hover:text-[#181818] cursor-pointer border-0 bg-transparent"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="max-h-[55vh] overflow-y-auto p-2">
              {searchItems.length === 0 ? (
                <div className="py-8 text-center text-[13px] text-[#686866]">
                  No matching pages found.
                </div>
              ) : (
                searchItems.map((item) => (
                  <button
                    key={`${item.kind}-${item.id}`}
                    type="button"
                    onClick={() => {
                      if (item.kind === "profile") {
                        onOpenProfileModal(item.id as StudentProfileRouteId);
                      } else {
                        onNavigate(item.id as StudentRouteId);
                      }
                      setSearchOpen(false);
                    }}
                    className="w-full flex items-center justify-between gap-3 rounded-xl px-3.5 py-2.5 text-left hover:bg-[#E9F3F0] transition-colors cursor-pointer border-0 bg-transparent"
                  >
                    <span className="text-[14px] text-[#181818]">{item.label}</span>
                    <span className="text-[11px] uppercase tracking-wider text-[#686866]">
                      {item.group}
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>,
        document.body
      )}
    </header>
  );
}
