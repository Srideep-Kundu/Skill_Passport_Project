import { useEffect, useState } from "react";
import { LogOut, Menu, X } from "lucide-react";
import { ThemeToggle } from "../ThemeToggle";
import { getBrandLogoSrc } from "../BrandLogo";
import {
  getRecruiterPrimaryCategoryConfig,
  getRecruiterRouteMeta,
  RECRUITER_PRIMARY_CATEGORIES,
  RECRUITER_PROFILE_MENU_ITEMS,
  type RecruiterPrimaryCategoryId,
  type RecruiterProfileRouteId,
  type RecruiterRouteId,
} from "../../navigation/recruiterNavigation";
import { PrimaryNavigationBar } from "./PrimaryNavigationBar";
import { RecruiterProfileMenu } from "./RecruiterProfileMenu";

interface RecruiterHeaderProps {
  email: string;
  fullName?: string | null;
  companyName?: string | null;
  profilePictureUrl?: string | null;
  role: string;
  activeRoute: RecruiterRouteId;
  activeProfileModalSection?: RecruiterProfileRouteId | null;
  onNavigate: (routeId: RecruiterRouteId) => void;
  onOpenProfileModal: (section: RecruiterProfileRouteId) => void;
  onSignOut: () => void;
  signOutLabel: string;
  isDarkMode: boolean;
}

export function RecruiterHeader({
  email,
  fullName,
  companyName,
  profilePictureUrl,
  role,
  activeRoute,
  activeProfileModalSection = null,
  onNavigate,
  onOpenProfileModal,
  onSignOut,
  signOutLabel,
  isDarkMode,
}: RecruiterHeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 10);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const routeMeta = getRecruiterRouteMeta(activeRoute);
  const displayName = fullName?.trim() || companyName?.trim() || email;

  const handleSelectCategory = (categoryId: string) => {
    const category = getRecruiterPrimaryCategoryConfig(categoryId as RecruiterPrimaryCategoryId);
    if (!category) return;
    onNavigate(category.defaultRouteId);
    setMobileMenuOpen(false);
  };

  const handleSelectSecondaryTab = (tabId: string) => {
    onNavigate(tabId as RecruiterRouteId);
    setMobileMenuOpen(false);
  };

  return (
    <header
      data-scrolled={scrolled ? "true" : "false"}
      style={
        scrolled
          ? {
              backdropFilter: "blur(20px) saturate(120%)",
              WebkitBackdropFilter: "blur(20px) saturate(120%)",
            }
          : undefined
      }
      className={`sticky top-0 z-40 w-full transition-all duration-200 lumina-header ${
        isDarkMode
          ? "text-[#D5D8D7]"
          : "bg-transparent backdrop-blur-md text-[#181818]"
      }`}
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between gap-4 py-3">
          {/* Left: Brand Identity */}
          <div className="flex items-center gap-3 min-w-0 shrink-0">
            <a
              href="/overview"
              onClick={(e) => {
                e.preventDefault();
                onNavigate("overview");
              }}
              className="flex items-center gap-2.5 min-w-0 shrink-0"
            >
              <div className="h-9 w-9 shrink-0 flex items-center justify-center p-0.5 overflow-hidden bg-transparent">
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
              items={RECRUITER_PRIMARY_CATEGORIES}
              activeId={routeMeta.primaryCategoryId}
              onSelect={handleSelectCategory}
              isDarkMode={isDarkMode}
              ariaLabel="Primary recruiter navigation"
            />
          </div>

          {/* Right Controls: Greeting, Theme Toggle & Standalone Circular Profile Avatar */}
          <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
            <span
              className={`hidden sm:inline max-w-[180px] truncate text-[13px] font-semibold ${
                isDarkMode ? "text-[#E8E6E3]" : "text-[#2B1A14]"
              }`}
              title={`Hi, ${displayName}`}
            >
              Hi, {displayName}
            </span>

            <ThemeToggle />

            <RecruiterProfileMenu
              email={email}
              fullName={fullName}
              companyName={companyName}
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
            <div className="space-y-2 max-h-[65vh] overflow-y-auto">
              {RECRUITER_PRIMARY_CATEGORIES.map((category) => {
                const isCategoryActive = routeMeta.primaryCategoryId === category.id;
                return (
                  <div key={category.id} className="space-y-1">
                    <button
                      type="button"
                      onClick={() => handleSelectCategory(category.id)}
                      aria-current={isCategoryActive ? "page" : undefined}
                      className={`w-full flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium text-left transition-colors cursor-pointer ${
                        isCategoryActive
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

                    {isCategoryActive && category.secondaryTabs.length > 0 && (
                      <div className="pl-3 space-y-1 border-l border-[var(--border)] ml-3">
                        {category.secondaryTabs.map((tab) => {
                          const isTabActive = routeMeta.secondaryTabId === tab.id;
                          return (
                            <button
                              key={tab.id}
                              type="button"
                              onClick={() => handleSelectSecondaryTab(tab.id)}
                              aria-current={isTabActive ? "page" : undefined}
                              className={`w-full text-left rounded-md px-2.5 py-1.5 text-xs transition-colors cursor-pointer ${
                                isTabActive
                                  ? isDarkMode
                                    ? "text-[#E8E6E3] font-semibold underline decoration-[#A66B46] underline-offset-4"
                                    : "text-[#2B1A14] font-semibold underline decoration-[#955025] underline-offset-4"
                                  : isDarkMode
                                  ? "text-[#969696] hover:text-[#E8E6E3]"
                                  : "text-[#796354] hover:text-[#2B1A14]"
                              }`}
                            >
                              {tab.label}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}

              <div className="pt-2 border-t border-[var(--border)] space-y-1">
                {RECRUITER_PROFILE_MENU_ITEMS.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      onOpenProfileModal(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full text-left rounded-lg px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                      isDarkMode
                        ? "text-[#C8C4C0] hover:bg-[#0A0A0A]"
                        : "text-[#2B1A14] hover:bg-[#F8F3EE]"
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
                <button
                  type="button"
                  onClick={() => {
                    setMobileMenuOpen(false);
                    onSignOut();
                  }}
                  className={`w-full flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-medium text-left transition-colors cursor-pointer ${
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
          </div>
        )}
      </div>
    </header>
  );
}
