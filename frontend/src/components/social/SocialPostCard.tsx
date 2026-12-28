import { useState } from "react";
import {
  Award,
  Bell,
  Bookmark,
  CheckCircle2,
  Code2,
  Edit2,
  ExternalLink,
  EyeOff,
  Flag,
  HelpCircle,
  MessageCircle,
  MoreHorizontal,
  Repeat2,
  Share2,
  ShieldCheck,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
import { api } from "../../api/service";
import { resolveApiAssetUrl } from "../../api/client";
import type {
  SocialComment,
  SocialPost,
  SocialReactionType,
} from "../../api/types";
import { getStudentInitials } from "../../navigation/studentNavigation";
import { SocialAuthorizedMedia } from "./SocialAuthorizedMedia";

const REACTIONS: Array<{ id: SocialReactionType; label: string; emoji: string }> = [
  { id: "appreciate", label: "Appreciate", emoji: "👏" },
  { id: "celebrate", label: "Celebrate", emoji: "🎉" },
  { id: "insightful", label: "Insightful", emoji: "💡" },
  { id: "support", label: "Support", emoji: "🤝" },
  { id: "curious", label: "Curious", emoji: "🧐" },
];

interface SocialPostCardProps {
  post: SocialPost;
  token: string;
  currentUserId: string;
  onOpenProfile: (studentId: string) => void;
  onTagClick?: (tag: string) => void;
  onRepost: (post: SocialPost) => void;
  onEdit: (post: SocialPost) => void;
  onUpdated: (post: SocialPost) => void;
  onRemoved: (postId: string) => void;
  onMessageUser: (studentId: string) => void;
}

export function SocialPostCard({
  post,
  token,
  currentUserId,
  onOpenProfile,
  onTagClick,
  onRepost,
  onEdit,
  onUpdated,
  onRemoved,
  onMessageUser,
}: SocialPostCardProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [showComments, setShowComments] = useState(false);
  const [comments, setComments] = useState<SocialComment[]>([]);
  const [loadingComments, setLoadingComments] = useState(false);
  const [commentText, setCommentText] = useState("");
  const [replyParentId, setReplyParentId] = useState<string | null>(null);
  const [editingCommentId, setEditingCommentId] = useState<string | null>(null);
  const [editingCommentText, setEditingCommentText] = useState("");
  const [copiedLink, setCopiedLink] = useState(false);

  // Collaboration Apply modal state
  const [showCollabApply, setShowCollabApply] = useState(false);
  const [applyRole, setApplyRole] = useState(
    post.collaboration?.available_roles[0] || "Contributor"
  );
  const [applyPitch, setApplyPitch] = useState("");

  // Skill Exchange request state
  const [showSxApply, setShowSxApply] = useState(false);
  const [sxOfferSkill, setSxOfferSkill] = useState(
    post.skill_exchange?.learn_skills[0] || ""
  );
  const [sxWantSkill, setSxWantSkill] = useState(
    post.skill_exchange?.teach_skills[0] || ""
  );
  const [sxMessage, setSxMessage] = useState("");

  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  const isOwner = post.author.id === currentUserId;
  const avatarSrc = resolveApiAssetUrl(post.author.profile_picture_url ?? null);

  async function toggleCommentsDrawer() {
    const next = !showComments;
    setShowComments(next);
    if (next && comments.length === 0) {
      setLoadingComments(true);
      try {
        const res = await api.getSocialComments(post.id, token);
        setComments(res);
      } finally {
        setLoadingComments(false);
      }
    }
  }

  async function handleReaction(reactionType: SocialReactionType) {
    try {
      const res = await api.reactSocialPost(post.id, reactionType, token);
      onUpdated({
        ...post,
        my_reaction: res.my_reaction,
        reaction_counts: res.reaction_counts,
        total_reactions: res.total_reactions,
      });
    } catch {
      // Ignore
    }
  }

  async function handleVote(optionId: string) {
    try {
      const updatedOpts = await api.voteSocialPoll(post.id, optionId, token);
      onUpdated({ ...post, poll_options: updatedOpts });
    } catch {
      // Ignore
    }
  }

  async function handleAddComment(e: React.FormEvent) {
    e.preventDefault();
    if (!commentText.trim()) return;
    const created = await api.createSocialComment(
      post.id,
      { content: commentText.trim(), parent_comment_id: replyParentId },
      token
    );
    setCommentText("");
    setReplyParentId(null);
    const reloaded = await api.getSocialComments(post.id, token);
    setComments(reloaded);
    onUpdated({ ...post, comments_count: post.comments_count + 1 });
    void created;
  }

  async function handleSaveCommentEdit(commentId: string) {
    if (!editingCommentText.trim()) return;
    await api.updateSocialComment(commentId, editingCommentText.trim(), token);
    setEditingCommentId(null);
    setEditingCommentText("");
    const reloaded = await api.getSocialComments(post.id, token);
    setComments(reloaded);
  }

  async function handleDeleteComment(commentId: string) {
    await api.deleteSocialComment(commentId, token);
    const reloaded = await api.getSocialComments(post.id, token);
    setComments(reloaded);
    onUpdated({ ...post, comments_count: Math.max(0, post.comments_count - 1) });
  }

  async function handleMarkHelpful(commentId: string) {
    const fb = await api.markSocialFeedbackHelpful(post.id, commentId, token);
    const reloaded = await api.getSocialComments(post.id, token);
    setComments(reloaded);
    onUpdated({ ...post, feedback_request: fb });
  }

  async function handleApplyCollab(e: React.FormEvent) {
    e.preventDefault();
    try {
      const updatedCollab = await api.applyToSocialCollaboration(
        post.id,
        { desired_role: applyRole, pitch: applyPitch },
        token
      );
      onUpdated({ ...post, collaboration: updatedCollab });
      setShowCollabApply(false);
      setApplyPitch("");
    } catch (err) {
      setStatusNotice(err instanceof Error ? err.message : "Could not apply.");
    }
  }

  async function handleCollabDecision(appId: string, decision: "accepted" | "rejected") {
    const updatedCollab = await api.decideSocialCollaborationApplication(
      appId,
      { status: decision },
      token
    );
    onUpdated({ ...post, collaboration: updatedCollab });
  }

  async function handleSxRequest(e: React.FormEvent) {
    e.preventDefault();
    if (!post.skill_exchange) return;
    try {
      const updatedSx = await api.requestSocialSkillExchange(
        post.skill_exchange.id,
        { offered_skill: sxOfferSkill, requested_skill: sxWantSkill, message: sxMessage },
        token
      );
      onUpdated({ ...post, skill_exchange: updatedSx });
      setShowSxApply(false);
    } catch (err) {
      setStatusNotice(err instanceof Error ? err.message : "Request failed.");
    }
  }

  function renderCommentNode(node: SocialComment, depth = 0) {
    const isCommentOwner = node.author.id === currentUserId;
    return (
      <div
        key={node.id}
        className={`space-y-2 ${depth > 0 ? "ml-6 border-l border-[var(--border)] pl-3" : ""}`}
      >
        <div className="rounded-xl border border-[var(--border)] p-3 text-xs space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onOpenProfile(node.author.id)}
                className="font-semibold text-[var(--text-primary)] hover:underline cursor-pointer"
              >
                {node.author.full_name}
              </button>
              {node.is_helpful && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-3 w-3" />
                  Helpful Review
                </span>
              )}
            </div>
            <span className="text-[10px] text-[var(--text-secondary)]">
              {new Date(node.created_at).toLocaleDateString()}
            </span>
          </div>

          {editingCommentId === node.id ? (
            <div className="flex gap-2">
              <input
                type="text"
                value={editingCommentText}
                onChange={(e) => setEditingCommentText(e.target.value)}
                className="flex-1 rounded-lg border border-[var(--border)] bg-transparent px-2.5 py-1 text-xs text-[var(--text-primary)]"
              />
              <button
                type="button"
                onClick={() => void handleSaveCommentEdit(node.id)}
                className="rounded-lg bg-[var(--accent)] px-2.5 py-1 text-white cursor-pointer"
              >
                Save
              </button>
              <button
                type="button"
                onClick={() => setEditingCommentId(null)}
                className="rounded-lg border border-[var(--border)] px-2 py-1 cursor-pointer"
              >
                Cancel
              </button>
            </div>
          ) : (
            <p className="text-[var(--text-primary)] whitespace-pre-wrap">{node.content}</p>
          )}

          <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--text-secondary)]">
            <button
              type="button"
              onClick={() => {
                setReplyParentId(node.id);
                setShowComments(true);
              }}
              className="hover:text-[var(--accent)] cursor-pointer"
            >
              Reply
            </button>
            {isOwner && post.feedback_request && !node.is_helpful && (
              <button
                type="button"
                onClick={() => void handleMarkHelpful(node.id)}
                className="text-emerald-600 dark:text-emerald-400 hover:underline cursor-pointer"
              >
                Mark Helpful
              </button>
            )}
            {isCommentOwner && (
              <button
                type="button"
                onClick={() => {
                  setEditingCommentId(node.id);
                  setEditingCommentText(node.content);
                }}
                className="hover:text-[var(--text-primary)] cursor-pointer"
              >
                Edit
              </button>
            )}
            {(isCommentOwner || isOwner) && (
              <button
                type="button"
                onClick={() => void handleDeleteComment(node.id)}
                className="hover:text-rose-500 cursor-pointer"
              >
                Delete
              </button>
            )}
          </div>
        </div>
        {node.replies.map((r) => renderCommentNode(r, depth + 1))}
      </div>
    );
  }

  const totalVotes = post.poll_options.reduce((sum, o) => sum + o.votes_count, 0);
  const showcaseMeta = post.post_type === "project_showcase" ? post.metadata_json : null;

  return (
    <article className="rounded-2xl border border-[var(--border)] p-5 space-y-4 transition-colors">
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={() => onOpenProfile(post.author.id)}
            className="relative h-11 w-11 shrink-0 rounded-full border border-[var(--border)] overflow-hidden flex items-center justify-center bg-[var(--surface)] text-xs font-semibold text-[var(--text-primary)] cursor-pointer"
          >
            {avatarSrc ? (
              <img src={avatarSrc} alt={post.author.full_name} className="h-full w-full object-cover" />
            ) : (
              getStudentInitials(post.author.full_name)
            )}
          </button>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <button
                type="button"
                onClick={() => onOpenProfile(post.author.id)}
                className="text-sm font-semibold text-[var(--text-primary)] hover:underline cursor-pointer"
              >
                {post.author.full_name}
              </button>
              {post.post_type !== "text" && post.post_type !== "media" && (
                <span className="font-mono text-[10px] uppercase tracking-wider rounded-full border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-2 py-0.5 text-[var(--accent)]">
                  {post.post_type.replaceAll("_", " ")}
                </span>
              )}
              {post.is_draft && (
                <span className="font-mono text-[10px] uppercase rounded-full border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-amber-600 dark:text-amber-400">
                  Draft
                </span>
              )}
            </div>
            <div className="text-xs text-[var(--text-secondary)]">
              {[post.author.headline || post.author.university, new Date(post.created_at).toLocaleString(), post.visibility]
                .filter(Boolean)
                .join(" · ")}
            </div>
          </div>
        </div>

        {/* Contextual Menu */}
        <div className="relative">
          <button
            type="button"
            aria-label="Post options"
            onClick={() => setMenuOpen((o) => !o)}
            className="rounded-lg p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <MoreHorizontal className="h-4 w-4" />
          </button>
          {menuOpen && (
            <div
              role="menu"
              className="lumina-elevated absolute right-0 mt-1 w-48 rounded-xl border border-[var(--border)] shadow-lg z-30 py-1 text-xs"
            >
              <button
                type="button"
                onClick={async () => {
                  const res = await api.toggleSocialDiscussionFollow(post.id, token);
                  onUpdated({ ...post, is_following_discussion: res.following });
                  setMenuOpen(false);
                }}
                className="w-full px-3 py-2 text-left flex items-center gap-2 hover:bg-[var(--surface)] cursor-pointer"
              >
                <Bell className="h-3.5 w-3.5" />
                <span>{post.is_following_discussion ? "Unfollow Discussion" : "Follow Discussion"}</span>
              </button>
              {isOwner && (
                <>
                  <button
                    type="button"
                    onClick={() => {
                      setMenuOpen(false);
                      onEdit(post);
                    }}
                    className="w-full px-3 py-2 text-left flex items-center gap-2 hover:bg-[var(--surface)] cursor-pointer"
                  >
                    <Edit2 className="h-3.5 w-3.5" />
                    <span>Edit Post</span>
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.deleteSocialPost(post.id, token);
                      onRemoved(post.id);
                      setMenuOpen(false);
                    }}
                    className="w-full px-3 py-2 text-left flex items-center gap-2 text-rose-500 hover:bg-[var(--surface)] cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>Delete Post</span>
                  </button>
                </>
              )}
              {!isOwner && (
                <>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.hideSocialPost(post.id, token);
                      onRemoved(post.id);
                      setMenuOpen(false);
                    }}
                    className="w-full px-3 py-2 text-left flex items-center gap-2 hover:bg-[var(--surface)] cursor-pointer"
                  >
                    <EyeOff className="h-3.5 w-3.5" />
                    <span>Hide Post</span>
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.submitSocialReport(
                        { target_type: "post", target_id: post.id, reason: "policy_violation" },
                        token
                      );
                      setStatusNotice("Post reported for moderation review.");
                      setMenuOpen(false);
                    }}
                    className="w-full px-3 py-2 text-left flex items-center gap-2 text-rose-500 hover:bg-[var(--surface)] cursor-pointer"
                  >
                    <Flag className="h-3.5 w-3.5" />
                    <span>Report Post</span>
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      {statusNotice && (
        <div className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--accent)]">
          {statusNotice}
        </div>
      )}

      {/* Distinct Structured Formats */}
      {post.post_type === "achievement" && (
        <div className="rounded-xl border border-amber-500/35 bg-amber-500/5 p-3.5 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Award className="h-5 w-5 text-amber-500 shrink-0" />
            <div>
              <div className="text-sm font-semibold text-[var(--text-primary)]">
                {post.title || "Career Journey Milestone"}
              </div>
              {typeof post.metadata_json.issuer === "string" && (
                <div className="text-xs text-[var(--text-secondary)]">
                  Issued by {post.metadata_json.issuer}
                </div>
              )}
            </div>
          </div>
          <span className="font-mono text-[10px] uppercase rounded-full border border-amber-500/40 px-2 py-0.5 text-amber-600 dark:text-amber-400">
            Milestone
          </span>
        </div>
      )}

      {post.title && post.post_type !== "achievement" && (
        <h3 className="text-base font-semibold text-[var(--text-primary)]">{post.title}</h3>
      )}

      {post.content && (
        <p className="text-sm text-[var(--text-primary)] whitespace-pre-wrap leading-relaxed">
          {post.content}
        </p>
      )}

      {post.hashtags.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {post.hashtags.map((tag) => (
            <button
              key={tag}
              type="button"
              onClick={() => onTagClick?.(tag)}
              className="text-xs font-medium text-[var(--accent)] hover:underline cursor-pointer"
            >
              #{tag}
            </button>
          ))}
        </div>
      )}

      {/* Project Showcase Panel (Feature 4) */}
      {showcaseMeta && (
        <div className="rounded-xl border border-[var(--border)] p-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text-primary)]">
              <Code2 className="h-4 w-4 text-[var(--accent)]" />
              <span>{String(showcaseMeta.project_name || post.title || "Project Showcase")}</span>
            </div>
            {typeof showcaseMeta.completion_status === "string" && (
              <span className="rounded-full border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] text-emerald-600 dark:text-emerald-400">
                {showcaseMeta.completion_status}
              </span>
            )}
          </div>
          {Array.isArray(showcaseMeta.tech_stack) && showcaseMeta.tech_stack.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {showcaseMeta.tech_stack.map((tech, idx) => (
                <span
                  key={idx}
                  className="rounded-full border border-[var(--border)] px-2.5 py-0.5 text-[11px] text-[var(--text-secondary)]"
                >
                  {String(tech)}
                </span>
              ))}
            </div>
          )}
          <div className="flex flex-wrap gap-2 text-xs">
            {typeof showcaseMeta.github_url === "string" && (
              <a
                href={showcaseMeta.github_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1 hover:border-[var(--accent)]"
              >
                <span>GitHub Repo</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
            {typeof showcaseMeta.live_demo_url === "string" && (
              <a
                href={showcaseMeta.live_demo_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1 hover:border-[var(--accent)]"
              >
                <span>Live Demo</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </div>
      )}

      {/* Collaboration Card (Feature 3) */}
      {post.collaboration && (
        <div className="rounded-xl border border-[var(--border)] p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-[var(--accent)]" />
              <span className="text-sm font-semibold text-[var(--text-primary)]">
                {post.collaboration.project_title}
              </span>
            </div>
            <span
              className={`font-mono text-[10px] uppercase rounded-full px-2.5 py-0.5 border ${
                post.collaboration.status === "open"
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                  : "border-[var(--border)] text-[var(--text-secondary)]"
              }`}
            >
              {post.collaboration.status} · {post.collaboration.existing_members.length}/
              {post.collaboration.team_size} Members
            </span>
          </div>

          {post.collaboration.available_roles.length > 0 && (
            <div className="text-xs text-[var(--text-secondary)]">
              Open Roles:{" "}
              <span className="text-[var(--text-primary)] font-medium">
                {post.collaboration.available_roles.join(", ")}
              </span>
            </div>
          )}

          {post.collaboration.required_skills.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {post.collaboration.required_skills.map((sk) => (
                <span
                  key={sk}
                  className="rounded-full border border-[var(--border)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)]"
                >
                  {sk}
                </span>
              ))}
            </div>
          )}

          {!isOwner && post.collaboration.status === "open" && (
            <div className="flex items-center gap-2">
              {post.collaboration.my_application_status ? (
                <span className="text-xs font-medium text-[var(--accent)]">
                  Application Status: {post.collaboration.my_application_status.toUpperCase()}
                </span>
              ) : (
                <button
                  type="button"
                  onClick={() => setShowCollabApply((v) => !v)}
                  className="rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
                >
                  Apply to Collaborate
                </button>
              )}
            </div>
          )}

          {showCollabApply && (
            <form onSubmit={handleApplyCollab} className="space-y-2 pt-2 border-t border-[var(--border)]">
              <input
                type="text"
                required
                value={applyRole}
                onChange={(e) => setApplyRole(e.target.value)}
                placeholder="Role you want to take"
                className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
              />
              <textarea
                rows={2}
                value={applyPitch}
                onChange={(e) => setApplyPitch(e.target.value)}
                placeholder="Short pitch & relevant experience..."
                className="w-full rounded-lg border border-[var(--border)] bg-transparent p-2.5 text-xs text-[var(--text-primary)]"
              />
              <button
                type="submit"
                className="rounded-lg bg-[var(--accent)] px-3 py-1 text-xs font-semibold text-white cursor-pointer"
              >
                Submit Application
              </button>
            </form>
          )}

          {isOwner && (
            <div className="space-y-2 pt-2 border-t border-[var(--border)]">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-[var(--text-primary)]">
                  Applications ({post.collaboration.applications.length})
                </span>
                <button
                  type="button"
                  onClick={async () => {
                    const nextStatus = post.collaboration?.status === "open" ? "closed" : "open";
                    const res = await api.setSocialCollaborationStatus(post.id, nextStatus, token);
                    onUpdated({ ...post, collaboration: res });
                  }}
                  className="text-[var(--accent)] hover:underline cursor-pointer"
                >
                  {post.collaboration.status === "open" ? "Close Recruitment" : "Reopen Recruitment"}
                </button>
              </div>
              {post.collaboration.applications.map((app) => (
                <div
                  key={app.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] p-2.5 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[var(--text-primary)]">
                      {app.applicant.full_name} · {app.desired_role}
                    </div>
                    {app.pitch && <div className="text-[var(--text-secondary)]">{app.pitch}</div>}
                  </div>
                  {app.status === "pending" ? (
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => void handleCollabDecision(app.id, "accepted")}
                        className="rounded bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white cursor-pointer"
                      >
                        Accept
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleCollabDecision(app.id, "rejected")}
                        className="rounded border border-[var(--border)] px-2.5 py-1 text-[11px] cursor-pointer"
                      >
                        Reject
                      </button>
                    </div>
                  ) : (
                    <span className="font-mono text-[10px] uppercase">{app.status}</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Skill Exchange Card (Feature 5) */}
      {post.skill_exchange && (
        <div className="rounded-xl border border-[var(--border)] p-4 space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-2.5">
              <div className="font-mono text-[10px] uppercase text-emerald-600 dark:text-emerald-400">
                Can Teach
              </div>
              <div className="mt-1 font-medium text-[var(--text-primary)]">
                {post.skill_exchange.teach_skills.join(", ")}
              </div>
            </div>
            <div className="rounded-lg border border-[var(--accent)]/25 bg-[var(--accent)]/5 p-2.5">
              <div className="font-mono text-[10px] uppercase text-[var(--accent)]">
                Wants to Learn
              </div>
              <div className="mt-1 font-medium text-[var(--text-primary)]">
                {post.skill_exchange.learn_skills.join(", ")}
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-secondary)]">
            <span>
              Level: {post.skill_exchange.experience_level} · {post.skill_exchange.availability}
            </span>
            {!isOwner && (
              <div className="flex items-center gap-2">
                {post.skill_exchange.my_request_status ? (
                  <span className="text-[var(--accent)] font-medium">
                    Exchange {post.skill_exchange.my_request_status}
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => setShowSxApply((v) => !v)}
                    className="inline-flex items-center gap-1 rounded-lg bg-[var(--accent)] px-3 py-1 font-semibold text-white cursor-pointer"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    <span>Propose Exchange</span>
                  </button>
                )}
              </div>
            )}
          </div>
          {showSxApply && (
            <form onSubmit={handleSxRequest} className="space-y-2 pt-2 border-t border-[var(--border)]">
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  required
                  value={sxOfferSkill}
                  onChange={(e) => setSxOfferSkill(e.target.value)}
                  placeholder="Skill you offer"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-2.5 py-1.5 text-xs"
                />
                <input
                  type="text"
                  required
                  value={sxWantSkill}
                  onChange={(e) => setSxWantSkill(e.target.value)}
                  placeholder="Skill you want"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-2.5 py-1.5 text-xs"
                />
              </div>
              <input
                type="text"
                value={sxMessage}
                onChange={(e) => setSxMessage(e.target.value)}
                placeholder="Quick note about availability..."
                className="w-full rounded-lg border border-[var(--border)] bg-transparent px-2.5 py-1.5 text-xs"
              />
              <button
                type="submit"
                className="rounded-lg bg-[var(--accent)] px-3 py-1 text-xs font-semibold text-white cursor-pointer"
              >
                Send Exchange Request
              </button>
            </form>
          )}
          {isOwner && post.skill_exchange.requests.length > 0 && (
            <div className="space-y-2 pt-2 border-t border-[var(--border)]">
              {post.skill_exchange.requests.map((req) => (
                <div
                  key={req.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] p-2 text-xs"
                >
                  <div>
                    <span className="font-semibold text-[var(--text-primary)]">
                      {req.requester.full_name}
                    </span>
                    <span className="text-[var(--text-secondary)]">
                      {" "}
                      offers {req.offered_skill} for {req.requested_skill}
                    </span>
                  </div>
                  {req.status === "pending" ? (
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={async () => {
                          await api.decideSocialSkillExchangeRequest(req.id, "accepted", token);
                          onMessageUser(req.requester.id);
                        }}
                        className="rounded bg-[var(--accent)] px-2.5 py-1 text-[11px] font-semibold text-white cursor-pointer"
                      >
                        Accept &amp; Message
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await api.decideSocialSkillExchangeRequest(req.id, "declined", token);
                        }}
                        className="rounded border border-[var(--border)] px-2 py-1 text-[11px] cursor-pointer"
                      >
                        Decline
                      </button>
                    </div>
                  ) : (
                    <span className="font-mono text-[10px] uppercase">{req.status}</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Feedback Request Banner (Feature 7) */}
      {post.feedback_request && (
        <div className="rounded-xl border border-[var(--border)] p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <HelpCircle className="h-4 w-4 text-[var(--accent)]" />
            <span className="font-medium text-[var(--text-primary)]">
              Feedback Category: {post.feedback_request.category.replaceAll("_", " ")}
            </span>
            {post.feedback_request.target_url && (
              <a
                href={post.feedback_request.target_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[var(--accent)] hover:underline inline-flex items-center gap-1"
              >
                <span>Inspect Artifact</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
          <div className="flex items-center gap-2">
            <span className="font-mono text-[10px] uppercase rounded-full border border-[var(--border)] px-2 py-0.5">
              {post.feedback_request.status}
            </span>
            {isOwner && (
              <button
                type="button"
                onClick={async () => {
                  const next = post.feedback_request?.status === "open" ? "closed" : "open";
                  const res = await api.setSocialFeedbackStatus(post.id, next, token);
                  onUpdated({ ...post, feedback_request: res });
                }}
                className="text-[var(--accent)] hover:underline cursor-pointer"
              >
                {post.feedback_request.status === "open" ? "Close Request" : "Reopen"}
              </button>
            )}
          </div>
        </div>
      )}

      {/* Poll Options */}
      {post.poll_options.length > 0 && (
        <div className="space-y-2">
          {post.poll_options.map((opt) => {
            const pct = totalVotes > 0 ? Math.round((opt.votes_count / totalVotes) * 100) : 0;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => void handleVote(opt.id)}
                className={`relative w-full overflow-hidden rounded-xl border px-3.5 py-2 text-left text-xs transition-colors cursor-pointer ${
                  opt.voted_by_me
                    ? "border-[var(--accent)] font-semibold"
                    : "border-[var(--border)] hover:border-[var(--accent)]/60"
                }`}
              >
                <div
                  className="absolute inset-y-0 left-0 bg-[var(--accent)]/12 transition-all"
                  style={{ width: `${pct}%` }}
                />
                <div className="relative flex items-center justify-between">
                  <span className="text-[var(--text-primary)]">{opt.label}</span>
                  <span className="font-mono text-[11px] text-[var(--text-secondary)]">
                    {pct}% ({opt.votes_count})
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      )}

      {/* Verified Evidence Cards (Feature 1) */}
      {post.evidence_items.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {post.evidence_items.map((ev) => {
            const snap = ev.snapshot_json || {};
            const isVerified = ev.verification_tier === "verified";
            return (
              <div
                key={ev.id}
                className="rounded-xl border border-[var(--border)] p-3 flex items-start justify-between gap-2 text-xs"
              >
                <div className="space-y-0.5 min-w-0">
                  <div className="flex items-center gap-1.5 font-semibold text-[var(--text-primary)]">
                    <ShieldCheck
                      className={`h-3.5 w-3.5 shrink-0 ${
                        isVerified ? "text-emerald-500" : "text-amber-500"
                      }`}
                    />
                    <span className="truncate">{String(snap.title || ev.source_kind)}</span>
                  </div>
                  {typeof snap.subtitle === "string" && (
                    <div className="text-[11px] text-[var(--text-secondary)] truncate">
                      {snap.subtitle}
                    </div>
                  )}
                </div>
                <span className="font-mono text-[10px] uppercase rounded-full border border-[var(--border)] px-2 py-0.5 shrink-0">
                  {ev.verification_tier}
                </span>
              </div>
            );
          })}
        </div>
      )}

      {/* Link Preview */}
      {post.link_preview && (
        <a
          href={post.link_preview.url}
          target="_blank"
          rel="noopener noreferrer"
          className="block rounded-xl border border-[var(--border)] p-3 text-xs hover:border-[var(--accent)] transition-colors"
        >
          <div className="flex items-center justify-between gap-2 font-semibold text-[var(--text-primary)]">
            <span className="truncate">{post.link_preview.title}</span>
            <ExternalLink className="h-3.5 w-3.5 shrink-0 text-[var(--text-secondary)]" />
          </div>
          <div className="text-[11px] text-[var(--text-secondary)] mt-0.5">
            {post.link_preview.domain}
          </div>
        </a>
      )}

      {/* Reposted Quote */}
      {post.repost_of && (
        <div className="rounded-xl border border-[var(--border)] p-3.5 text-xs space-y-1 opacity-90">
          <div className="flex items-center gap-1.5 font-semibold text-[var(--text-primary)]">
            <Repeat2 className="h-3.5 w-3.5 text-[var(--accent)]" />
            <span>{post.repost_of.author.full_name}</span>
          </div>
          {post.repost_of.title && (
            <div className="font-medium text-[var(--text-primary)]">{post.repost_of.title}</div>
          )}
          <p className="text-[var(--text-secondary)] line-clamp-3">{post.repost_of.content}</p>
        </div>
      )}

      {/* Attached Media */}
      {post.media.length > 0 && <SocialAuthorizedMedia items={post.media} token={token} />}

      {/* Engagement Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[var(--border)]">
        <div className="flex flex-wrap items-center gap-1">
          {REACTIONS.map((rx) => {
            const active = post.my_reaction === rx.id;
            const count = post.reaction_counts[rx.id] || 0;
            return (
              <button
                key={rx.id}
                type="button"
                onClick={() => void handleReaction(rx.id)}
                title={rx.label}
                className={`inline-flex items-center gap-1 rounded-full border px-2 py-1 text-[11px] transition-colors cursor-pointer ${
                  active
                    ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                    : "border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                <span>{rx.emoji}</span>
                {count > 0 && <span className="font-mono">{count}</span>}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
          <button
            type="button"
            onClick={() => void toggleCommentsDrawer()}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 hover:bg-[var(--surface)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <MessageCircle className="h-3.5 w-3.5" />
            <span>{post.comments_count}</span>
          </button>
          <button
            type="button"
            onClick={() => onRepost(post)}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 hover:bg-[var(--surface)] hover:text-[var(--text-primary)] cursor-pointer"
            title="Repost"
          >
            <Repeat2 className="h-3.5 w-3.5" />
            <span>{post.reposts_count}</span>
          </button>
          <button
            type="button"
            onClick={async () => {
              const res = await api.toggleSocialBookmark(post.id, token);
              onUpdated({ ...post, is_bookmarked: res.bookmarked });
            }}
            className={`rounded-lg p-1.5 hover:bg-[var(--surface)] cursor-pointer ${
              post.is_bookmarked ? "text-[var(--accent)]" : ""
            }`}
            title="Bookmark post"
          >
            <Bookmark className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => {
              const url = `${window.location.origin}/social/feed?post=${post.id}`;
              navigator.clipboard?.writeText(url).catch(() => undefined);
              setCopiedLink(true);
              setTimeout(() => setCopiedLink(false), 1800);
            }}
            className="rounded-lg p-1.5 hover:bg-[var(--surface)] cursor-pointer"
            title="Copy share link"
          >
            <Share2 className="h-3.5 w-3.5" />
          </button>
          {copiedLink && <span className="text-[11px] text-[var(--accent)]">Copied!</span>}
        </div>
      </div>

      {/* Comments Drawer */}
      {showComments && (
        <div className="space-y-3 pt-2 border-t border-[var(--border)]">
          <form onSubmit={handleAddComment} className="space-y-2">
            {replyParentId && (
              <div className="flex items-center justify-between text-[11px] text-[var(--accent)]">
                <span>Replying to comment</span>
                <button
                  type="button"
                  onClick={() => setReplyParentId(null)}
                  className="underline cursor-pointer"
                >
                  Cancel reply
                </button>
              </div>
            )}
            <div className="flex gap-2">
              <input
                type="text"
                value={commentText}
                onChange={(e) => setCommentText(e.target.value)}
                placeholder="Write a constructive comment..."
                className="flex-1 rounded-xl border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
              />
              <button
                type="submit"
                className="rounded-xl bg-[var(--accent)] px-3.5 py-1.5 text-xs font-semibold text-white cursor-pointer"
              >
                Reply
              </button>
            </div>
          </form>

          {loadingComments ? (
            <div className="text-xs text-[var(--text-secondary)]">Loading comments...</div>
          ) : comments.length === 0 ? (
            <div className="text-xs text-[var(--text-secondary)]">No comments yet.</div>
          ) : (
            <div className="space-y-2.5">{comments.map((c) => renderCommentNode(c))}</div>
          )}
        </div>
      )}
    </article>
  );
}
