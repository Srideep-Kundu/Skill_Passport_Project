import { useState } from "react";
import { LogOut, Menu, X } from "lucide-react";
import { ThemeToggle } from "../ThemeToggle";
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
      style={{ background: "var(--bg1)" }}
      className={`lumina-header sticky top-0 z-40 w-full transition-colors ${
        isDarkMode
          ? "border-b border-[#63331C] text-[#E8E6E3]"
          : "border-b-[1.5px] border-[#955025] text-[#2B1A14]"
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
                className={`h-9 w-9 shrink-0 rounded-full border flex items-center justify-center p-0.5 overflow-hidden ${
                  isDarkMode ? "bg-[#100905] border-[#24150D]" : "bg-[#FFFFFF] border-[#955025]/40"
                }`}
              >
                <img
                  src="/branding/favicon.svg"
                  alt="Lumina Intel Logo"
                  className="h-full w-full object-contain"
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

          {/* Right Controls: Notifications, Greeting, Theme Toggle & Standalone Circular Profile Avatar */}
          <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
            {token && (
              <SocialNotificationsBell
                token={token}
                isDarkMode={isDarkMode}
                onNavigatePath={(path) => onNavigate(resolveStudentRouteFromPath(path).routeId)}
              />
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
    </header>
  );
}
