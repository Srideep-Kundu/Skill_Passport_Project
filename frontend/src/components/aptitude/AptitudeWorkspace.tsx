import { useCallback, useEffect, useState } from "react";
import { aptitudeApi } from "../../api/aptitudeService";
import { errorMessage } from "../../api/client";
import type { AptitudeCategory, AptitudeSession, AptitudeTabId } from "../../api/aptitudeTypes";
import { AptitudeAnalyticsView } from "./AptitudeAnalyticsView";
import { AptitudeArenaView } from "./AptitudeArenaView";
import { AptitudeDashboardView } from "./AptitudeDashboardView";
import { AptitudeMockTestsView } from "./AptitudeMockTestsView";
import { AptitudePracticeView } from "./AptitudePracticeView";
import { AptitudeRevisionView } from "./AptitudeRevisionView";

const APTITUDE_TABS: readonly { id: AptitudeTabId; label: string }[] = [
  { id: "dashboard", label: "Dashboard" },
  { id: "practice", label: "Practice" },
  { id: "mock_tests", label: "Mock Tests" },
  { id: "arena", label: "Arena" },
  { id: "analytics", label: "Analytics" },
  { id: "revision", label: "Revision" },
];

export function AptitudeWorkspace({ token }: { token: string }) {
  const [activeTab, setActiveTab] = useState<AptitudeTabId>("dashboard");
  const [categories, setCategories] = useState<AptitudeCategory[]>([]);
  const [pendingSession, setPendingSession] = useState<AptitudeSession | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadCategories = useCallback(async () => {
    try {
      const res = await aptitudeApi.getCategories(token);
      setCategories(res);
    } catch (err) {
      setError(errorMessage(err, "Unable to load aptitude categories."));
    }
  }, [token]);

  useEffect(() => {
    void loadCategories();
  }, [loadCategories]);

  async function handleStartDailyChallenge() {
    setError(null);
    try {
      const session = await aptitudeApi.startDailyChallenge(token);
      setPendingSession(session);
      setActiveTab("practice");
    } catch (err) {
      setError(errorMessage(err, "Unable to start today's daily challenge."));
    }
  }

  return (
    <section data-testid="aptitude-workspace" className="w-full space-y-6">
      {/* Compact Horizontal Internal Navigation */}
      <nav
        aria-label="Aptitude sections"
        className="flex items-center gap-6 overflow-x-auto border-b border-[var(--border)] pb-0"
      >
        {APTITUDE_TABS.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => setActiveTab(tab.id)}
              className={`relative whitespace-nowrap pb-3 text-xs sm:text-sm font-medium transition cursor-pointer ${
                isActive ? "text-[var(--text-primary)]" : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {tab.label}
              {isActive && (
                <span className="absolute bottom-0 left-0 right-0 h-[2px] rounded-full bg-[var(--accent)]" />
              )}
            </button>
          );
        })}
      </nav>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-400">
          {error}
        </div>
      )}

      {activeTab === "dashboard" && (
        <AptitudeDashboardView
          token={token}
          onSwitchTab={setActiveTab}
          onStartDailyChallenge={() => void handleStartDailyChallenge()}
        />
      )}

      {activeTab === "practice" && (
        <AptitudePracticeView
          token={token}
          categories={categories}
          initialSession={pendingSession}
          onClearInitialSession={() => setPendingSession(null)}
        />
      )}

      {activeTab === "mock_tests" && (
        <AptitudeMockTestsView token={token} categories={categories} />
      )}

      {activeTab === "arena" && (
        <AptitudeArenaView token={token} categories={categories} />
      )}

      {activeTab === "analytics" && (
        <AptitudeAnalyticsView token={token} categories={categories} />
      )}

      {activeTab === "revision" && (
        <AptitudeRevisionView
          token={token}
          onPracticeSimilar={() => setActiveTab("practice")}
        />
      )}
    </section>
  );
}
