import { useCallback, useEffect, useState } from "react";
import {
  Award,
  Bookmark,
  Code2,
  Compass,
  FileEdit,
  Filter,
  MessageSquarePlus,
  PenSquare,
  Search,
  Sparkles,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api } from "../../api/service";
import type {
  SocialDiscoveryPanel,
  SocialPost,
  SocialPostType,
} from "../../api/types";
import { SocialPostCard } from "./SocialPostCard";
import { SocialPostComposerModal } from "./SocialPostComposerModal";

interface SocialFeedViewProps {
  token: string;
  currentUserId: string;
  onOpenProfile: (studentId: string) => void;
  onMessageUser: (studentId: string) => void;
}

const FEED_FILTERS: Array<{ id: string; label: string }> = [
  { id: "for_you", label: "For You" },
  { id: "following", label: "Following" },
  { id: "latest", label: "Latest" },
  { id: "campus", label: "Campus" },
  { id: "projects", label: "Projects" },
  { id: "collaborations", label: "Collaborations" },
  { id: "achievements", label: "Achievements" },
];

export function SocialFeedView({
  token,
  currentUserId,
  onOpenProfile,
  onMessageUser,
}: SocialFeedViewProps) {
  const [activeFilter, setActiveFilter] = useState("for_you");
  const [activeTag, setActiveTag] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [posts, setPosts] = useState<SocialPost[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [discovery, setDiscovery] = useState<SocialDiscoveryPanel | null>(null);
  const [showMobileDiscovery, setShowMobileDiscovery] = useState(false);

  const [composerOpen, setComposerOpen] = useState(false);
  const [composerType, setComposerType] = useState<SocialPostType>("text");
  const [editingPost, setEditingPost] = useState<SocialPost | null>(null);
  const [repostTarget, setRepostTarget] = useState<SocialPost | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadFeed = useCallback(
    async (cursor?: string) => {
      if (!cursor) setLoading(true);
      setError(null);
      try {
        const page = await api.getSocialFeed(
          {
            filter: activeFilter,
            tag: activeTag ?? undefined,
            search: searchTerm.trim() || undefined,
            cursor,
            limit: 15,
          },
          token
        );
        if (cursor) {
          setPosts((prev) => [...prev, ...page.items]);
        } else {
          setPosts(page.items);
        }
        setNextCursor(page.next_cursor ?? null);
        setHasMore(page.has_more);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load feed.");
      } finally {
        setLoading(false);
      }
    },
    [activeFilter, activeTag, searchTerm, token]
  );

  const loadDiscovery = useCallback(async () => {
    try {
      const panel = await api.getSocialDiscovery(token);
      setDiscovery(panel);
    } catch {
      // Fail softly if discovery panel unavailable
    }
  }, [token]);

  useEffect(() => {
    void loadFeed();
  }, [loadFeed]);

  useEffect(() => {
    void loadDiscovery();
  }, [loadDiscovery]);

  function openComposer(mode: SocialPostType, edit: SocialPost | null = null, repost: SocialPost | null = null) {
    setComposerType(mode);
    setEditingPost(edit);
    setRepostTarget(repost);
    setComposerOpen(true);
  }

  async function handleQuickConnect(studentId: string) {
    try {
      await api.sendSocialConnectionRequest(studentId, undefined, token);
      await loadDiscovery();
    } catch {
      // Ignore
    }
  }

  const discoverySidebar = (
    <div className="space-y-4">
      {/* Intelligent Connection Suggestions */}
      <section className="rounded-2xl border border-[var(--border)] p-4 space-y-3">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-primary)]">
          <Sparkles className="h-4 w-4 text-[var(--accent)]" />
          <span>People You Should Know</span>
        </div>
        {discovery?.suggested_connections.length ? (
          <div className="space-y-3">
            {discovery.suggested_connections.map((u) => (
              <div key={u.id} className="space-y-1.5 pb-2.5 border-b border-[var(--border)] last:border-b-0 last:pb-0">
                <div className="flex items-start justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onOpenProfile(u.id)}
                    className="text-left min-w-0 cursor-pointer"
                  >
                    <div className="text-xs font-semibold text-[var(--text-primary)] hover:underline truncate">
                      {u.full_name}
                    </div>
                    <div className="text-[11px] text-[var(--text-secondary)] truncate">
                      {u.headline || u.university || "Lumina Student"}
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleQuickConnect(u.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-[var(--accent)]/40 px-2 py-1 text-[11px] font-medium text-[var(--accent)] hover:bg-[var(--accent)]/10 shrink-0 cursor-pointer"
                  >
                    <UserPlus className="h-3 w-3" />
                    <span>Connect</span>
                  </button>
                </div>
                {u.recommendation_reasons[0] && (
                  <p className="text-[11px] text-[var(--text-secondary)]">
                    {u.recommendation_reasons[0]}
                  </p>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-[var(--text-secondary)]">
            Complete your skills and career goals to unlock tailored peer matches.
          </p>
        )}
      </section>

      {/* Active Collaborations */}
      <section className="rounded-2xl border border-[var(--border)] p-4 space-y-3">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-primary)]">
          <Users className="h-4 w-4 text-[var(--accent)]" />
          <span>Open Collaborations</span>
        </div>
        {discovery?.collaboration_opportunities.length ? (
          <div className="space-y-2.5">
            {discovery.collaboration_opportunities.map((c) => (
              <div
                key={c.id}
                className="rounded-xl border border-[var(--border)] p-2.5 text-xs space-y-1 cursor-pointer hover:border-[var(--accent)]"
                onClick={() => setActiveFilter("collaborations")}
              >
                <div className="font-semibold text-[var(--text-primary)]">
                  {c.collaboration?.project_title || c.title || "Collaboration"}
                </div>
                <div className="text-[11px] text-[var(--text-secondary)]">
                  Roles: {c.collaboration?.available_roles.slice(0, 2).join(", ") || "Open"}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-[var(--text-secondary)]">No open collaboration posts yet.</p>
        )}
      </section>

      {/* Compatible Skill Exchanges */}
      <section className="rounded-2xl border border-[var(--border)] p-4 space-y-3">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-primary)]">
          <Compass className="h-4 w-4 text-[var(--accent)]" />
          <span>Skill Exchanges</span>
        </div>
        {discovery?.compatible_skill_exchanges.length ? (
          <div className="space-y-2.5">
            {discovery.compatible_skill_exchanges.map((sx) => (
              <div key={sx.id} className="rounded-xl border border-[var(--border)] p-2.5 text-xs space-y-1">
                <div className="font-semibold text-[var(--text-primary)]">
                  {sx.student?.full_name || "Peer"}
                </div>
                <div className="text-[11px] text-[var(--text-secondary)]">
                  {sx.compatibility_reason}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-[var(--text-secondary)]">
            Share a Skill Exchange post to match with peer mentors.
          </p>
        )}
      </section>
    </div>
  );

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* Main Feed (~70% / 8 columns) */}
      <div className="lg:col-span-8 space-y-4">
        {/* Compact Composer Trigger Card */}
        <div className="rounded-2xl border border-[var(--border)] p-4 space-y-3">
          <button
            type="button"
            onClick={() => openComposer("text")}
            className="w-full text-left rounded-xl border border-[var(--border)] px-4 py-2.5 text-sm text-[var(--text-secondary)] hover:border-[var(--accent)] transition-colors cursor-pointer"
          >
            Share an engineering insight, showcase a project, or ask for feedback...
          </button>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <button
              type="button"
              onClick={() => openComposer("project_showcase")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
            >
              <Code2 className="h-3.5 w-3.5 text-[var(--accent)]" />
              <span>Project</span>
            </button>
            <button
              type="button"
              onClick={() => openComposer("collaboration")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
            >
              <Users className="h-3.5 w-3.5 text-[var(--accent)]" />
              <span>Collaborate</span>
            </button>
            <button
              type="button"
              onClick={() => openComposer("skill_exchange")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5 text-[var(--accent)]" />
              <span>Skill Swap</span>
            </button>
            <button
              type="button"
              onClick={() => openComposer("achievement")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
            >
              <Award className="h-3.5 w-3.5 text-[var(--accent)]" />
              <span>Milestone</span>
            </button>
            <button
              type="button"
              onClick={() => openComposer("feedback_request")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
            >
              <MessageSquarePlus className="h-3.5 w-3.5 text-[var(--accent)]" />
              <span>Feedback</span>
            </button>
            <button
              type="button"
              onClick={() => openComposer("text")}
              className="ml-auto inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3 py-1.5 font-semibold text-white hover:opacity-90 cursor-pointer"
            >
              <PenSquare className="h-3.5 w-3.5" />
              <span>Create Post</span>
            </button>
          </div>
        </div>

        {/* Feed Filters & Contextual Saved / My Posts Controls */}
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {FEED_FILTERS.map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setActiveFilter(f.id)}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  activeFilter === f.id
                    ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                    : "border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {f.label}
              </button>
            ))}

            <div className="ml-auto flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setActiveFilter("saved")}
                className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs cursor-pointer ${
                  activeFilter === "saved"
                    ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                    : "border-[var(--border)] text-[var(--text-secondary)]"
                }`}
              >
                <Bookmark className="h-3 w-3" />
                <span>Saved</span>
              </button>
              <button
                type="button"
                onClick={() => setActiveFilter("mine")}
                className={`rounded-full border px-2.5 py-1 text-xs cursor-pointer ${
                  activeFilter === "mine"
                    ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                    : "border-[var(--border)] text-[var(--text-secondary)]"
                }`}
              >
                My Posts
              </button>
              <button
                type="button"
                onClick={() => setActiveFilter("drafts")}
                className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs cursor-pointer ${
                  activeFilter === "drafts"
                    ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                    : "border-[var(--border)] text-[var(--text-secondary)]"
                }`}
              >
                <FileEdit className="h-3 w-3" />
                <span>Drafts</span>
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[var(--text-secondary)]" />
              <input
                type="search"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Filter stream by keyword or hashtag..."
                className="w-full rounded-xl border border-[var(--border)] bg-transparent pl-8 pr-3 py-1.5 text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
              />
            </div>

            {activeTag && (
              <button
                type="button"
                onClick={() => setActiveTag(null)}
                className="inline-flex items-center gap-1 rounded-full border border-[var(--accent)] px-2.5 py-1 text-xs text-[var(--accent)] cursor-pointer"
              >
                <span>#{activeTag}</span>
                <X className="h-3 w-3" />
              </button>
            )}

            <button
              type="button"
              onClick={() => setShowMobileDiscovery((v) => !v)}
              className="lg:hidden inline-flex items-center gap-1.5 rounded-xl border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] cursor-pointer"
            >
              <Filter className="h-3.5 w-3.5 text-[var(--accent)]" />
              <span>{showMobileDiscovery ? "Hide Discovery" : "Discovery"}</span>
            </button>
          </div>
        </div>

        {showMobileDiscovery && <div className="lg:hidden">{discoverySidebar}</div>}

        {error && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-500">
            {error}
          </div>
        )}

        {/* Post Stream */}
        {loading && posts.length === 0 ? (
          <div className="py-12 text-center text-sm text-[var(--text-secondary)]">
            Loading your social stream...
          </div>
        ) : posts.length === 0 ? (
          <div className="rounded-2xl border border-[var(--border)] p-10 text-center space-y-2">
            <p className="text-sm font-medium text-[var(--text-primary)]">
              No posts match this view yet.
            </p>
            <p className="text-xs text-[var(--text-secondary)]">
              Publish a verified skill update, showcase a project, or switch feed filters.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {posts.map((post) => (
              <SocialPostCard
                key={post.id}
                post={post}
                token={token}
                currentUserId={currentUserId}
                onOpenProfile={onOpenProfile}
                onTagClick={(tag) => setActiveTag(tag)}
                onRepost={(p) => openComposer("repost", null, p)}
                onEdit={(p) => openComposer(p.post_type, p, null)}
                onUpdated={(updated) =>
                  setPosts((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
                }
                onRemoved={(postId) =>
                  setPosts((prev) => prev.filter((item) => item.id !== postId))
                }
                onMessageUser={onMessageUser}
              />
            ))}

            {hasMore && nextCursor && (
              <div className="pt-2 text-center">
                <button
                  type="button"
                  onClick={() => void loadFeed(nextCursor)}
                  className="rounded-xl border border-[var(--border)] px-5 py-2 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
                >
                  Load more posts
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Right Contextual Discovery Panel (~30% / 4 columns on desktop) */}
      <aside className="hidden lg:block lg:col-span-4 sticky top-20">
        {discoverySidebar}
      </aside>

      <SocialPostComposerModal
        open={composerOpen}
        token={token}
        initialType={composerType}
        editingPost={editingPost}
        repostTarget={repostTarget}
        onClose={() => setComposerOpen(false)}
        onSaved={(savedPost) => {
          if (editingPost) {
            setPosts((prev) => prev.map((p) => (p.id === savedPost.id ? savedPost : p)));
          } else if (!savedPost.is_draft || activeFilter === "drafts") {
            setPosts((prev) => [savedPost, ...prev]);
          }
          void loadDiscovery();
        }}
      />
    </div>
  );
}
