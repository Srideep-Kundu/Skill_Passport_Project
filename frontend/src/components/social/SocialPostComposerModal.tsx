import { useEffect, useRef, useState } from "react";
import {
  Award,
  Briefcase,
  Code2,
  Link2,
  MessageSquarePlus,
  Paperclip,
  Plus,
  Repeat2,
  ShieldCheck,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { api } from "../../api/service";
import type {
  SocialCareerMilestoneSelectable,
  SocialEvidenceSelectable,
  SocialMediaAttachment,
  SocialPost,
  SocialPostCreateInput,
  SocialPostType,
  SocialVisibility,
} from "../../api/types";

interface SocialPostComposerModalProps {
  open: boolean;
  token: string;
  initialType?: SocialPostType;
  editingPost?: SocialPost | null;
  repostTarget?: SocialPost | null;
  onClose: () => void;
  onSaved: (post: SocialPost) => void;
}

const POST_MODES: Array<{ id: SocialPostType; label: string }> = [
  { id: "text", label: "Post" },
  { id: "project_showcase", label: "Project Showcase" },
  { id: "collaboration", label: "Collaboration" },
  { id: "skill_exchange", label: "Skill Exchange" },
  { id: "achievement", label: "Career Journey" },
  { id: "feedback_request", label: "Feedback" },
  { id: "poll", label: "Poll" },
];

export function SocialPostComposerModal({
  open,
  token,
  initialType = "text",
  editingPost = null,
  repostTarget = null,
  onClose,
  onSaved,
}: SocialPostComposerModalProps) {
  const [postType, setPostType] = useState<SocialPostType>(
    repostTarget ? "repost" : editingPost?.post_type ?? initialType
  );
  const [title, setTitle] = useState(editingPost?.title ?? "");
  const [content, setContent] = useState(editingPost?.content ?? "");
  const [visibility, setVisibility] = useState<SocialVisibility>(
    editingPost?.visibility ?? "public"
  );
  const [linkUrl, setLinkUrl] = useState(editingPost?.link_url ?? "");
  const [linkPreview, setLinkPreview] = useState(editingPost?.link_preview ?? null);
  const [media, setMedia] = useState<SocialMediaAttachment[]>(editingPost?.media ?? []);
  const [uploadPct, setUploadPct] = useState<number | null>(null);

  // Evidence attachments (Feature 1)
  const [evidenceOptions, setEvidenceOptions] = useState<SocialEvidenceSelectable[]>([]);
  const [selectedEvidence, setSelectedEvidence] = useState<Array<{ source_kind: string; source_id: string }>>([]);
  const [showEvidencePicker, setShowEvidencePicker] = useState(false);

  // Career milestones (Feature 6)
  const [milestones, setMilestones] = useState<SocialCareerMilestoneSelectable[]>([]);
  const [milestoneCategory, setMilestoneCategory] = useState("hackathon_achievement");
  const [milestoneIssuer, setMilestoneIssuer] = useState("");

  // Poll
  const [pollOptions, setPollOptions] = useState<string[]>(["", ""]);

  // Project showcase (Feature 4)
  const [projectName, setProjectName] = useState("");
  const [techStackText, setTechStackText] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [liveDemoUrl, setLiveDemoUrl] = useState("");
  const [completionStatus, setCompletionStatus] = useState("In Production");
  const [contributorsText, setContributorsText] = useState("");

  // Collaboration (Feature 3)
  const [collabTitle, setCollabTitle] = useState("");
  const [collabType, setCollabType] = useState<"hackathon" | "academic" | "research" | "open_source" | "startup">("hackathon");
  const [collabSkills, setCollabSkills] = useState("");
  const [collabRoles, setCollabRoles] = useState("");
  const [collabTeamSize, setCollabTeamSize] = useState(4);
  const [collabDeadline, setCollabDeadline] = useState("");

  // Skill Exchange (Feature 5)
  const [teachSkills, setTeachSkills] = useState("");
  const [learnSkills, setLearnSkills] = useState("");
  const [sxLevel, setSxLevel] = useState<"beginner" | "intermediate" | "advanced">("intermediate");
  const [sxAvailability, setSxAvailability] = useState("Weekends / Flexible");
  const [sxContact, setSxContact] = useState<"lumina_messages" | "scheduled_call" | "async_review">("lumina_messages");

  // Constructive Feedback (Feature 7)
  const [fbCategory, setFbCategory] = useState<
    "resume" | "github_project" | "portfolio" | "academic_project" | "professional_dev"
  >("github_project");
  const [fbTargetUrl, setFbTargetUrl] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setPostType(repostTarget ? "repost" : editingPost?.post_type ?? initialType);
    setTitle(editingPost?.title ?? "");
    setContent(editingPost?.content ?? "");
    setVisibility(editingPost?.visibility ?? "public");
    setLinkUrl(editingPost?.link_url ?? "");
    setLinkPreview(editingPost?.link_preview ?? null);
    setMedia(editingPost?.media ?? []);
    setError(null);

    api.getSocialEvidenceOptions(token).then(setEvidenceOptions).catch(() => undefined);
    api.getSocialMilestoneOptions(token).then(setMilestones).catch(() => undefined);
  }, [open, initialType, editingPost, repostTarget, token]);

  if (!open) return null;

  async function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setUploadPct(0);
    setError(null);
    try {
      const uploaded = await api.uploadSocialMediaWithProgress(file, token, (p) => setUploadPct(p));
      setMedia((prev) => [...prev, uploaded]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload file.");
    } finally {
      setUploadPct(null);
    }
  }

  async function handlePreviewLink() {
    if (!linkUrl.trim()) return;
    setError(null);
    try {
      const res = await api.previewSocialLink(linkUrl.trim(), token);
      setLinkPreview(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid http/https URL.");
    }
  }

  function applyMilestone(ms: SocialCareerMilestoneSelectable) {
    setTitle(ms.title);
    setMilestoneCategory(ms.milestone_kind);
    setMilestoneIssuer(ms.subtitle || "");
    if (!content.trim()) {
      setContent(`Excited to share a verified career milestone: ${ms.title}${ms.subtitle ? ` (${ms.subtitle})` : ""}.`);
    }
  }

  async function handleSubmit(asDraft: boolean) {
    setSubmitting(true);
    setError(null);
    try {
      if (editingPost) {
        const updated = await api.updateSocialPost(
          editingPost.id,
          {
            title: title.trim() || null,
            content,
            visibility,
            is_draft: asDraft,
            link_url: linkUrl.trim() || null,
          },
          token
        );
        onSaved(updated);
        onClose();
        return;
      }

      const splitCsv = (val: string) =>
        val
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);

      const metadata: Record<string, unknown> = {};
      if (postType === "project_showcase") {
        metadata.project_name = projectName.trim() || title.trim() || "Student Project";
        metadata.tech_stack = splitCsv(techStackText);
        if (githubUrl.trim()) metadata.github_url = githubUrl.trim();
        if (liveDemoUrl.trim()) metadata.live_demo_url = liveDemoUrl.trim();
        metadata.completion_status = completionStatus;
        metadata.contributors = splitCsv(contributorsText);
      } else if (postType === "achievement") {
        metadata.milestone_category = milestoneCategory;
        if (milestoneIssuer.trim()) metadata.issuer = milestoneIssuer.trim();
      }

      const payload: SocialPostCreateInput = {
        post_type: media.length > 0 && postType === "text" ? "media" : postType,
        title: title.trim() || null,
        content,
        visibility,
        is_draft: asDraft,
        media_ids: media.map((m) => m.id),
        link_url: linkUrl.trim() || null,
        evidence_attachments: selectedEvidence,
        repost_of_id: repostTarget?.id ?? null,
        metadata_json: metadata,
      };

      if (postType === "poll") {
        payload.poll_options = pollOptions.map((o) => o.trim()).filter(Boolean);
      }
      if (postType === "collaboration") {
        payload.collaboration = {
          project_title: collabTitle.trim() || title.trim() || "Student Collaboration",
          collaboration_type: collabType,
          required_skills: splitCsv(collabSkills),
          available_roles: splitCsv(collabRoles),
          team_size: collabTeamSize,
          deadline: collabDeadline ? new Date(collabDeadline).toISOString() : null,
        };
      }
      if (postType === "skill_exchange") {
        payload.skill_exchange = {
          teach_skills: splitCsv(teachSkills),
          learn_skills: splitCsv(learnSkills),
          experience_level: sxLevel,
          availability: sxAvailability.trim() || "Flexible",
          preferred_contact: sxContact,
        };
      }
      if (postType === "feedback_request") {
        payload.feedback_request = {
          category: fbCategory,
          target_url: fbTargetUrl.trim() || null,
        };
      }

      const created = await api.createSocialPost(payload, token);
      onSaved(created);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save post.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Create social post"
        className="lumina-glass-modal w-full max-w-2xl max-h-[88vh] overflow-y-auto rounded-2xl p-6 space-y-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            {editingPost ? "Edit Post" : repostTarget ? "Repost with Commentary" : "Share with the Lumina Network"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close composer"
            className="rounded-lg p-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {!editingPost && !repostTarget && (
          <div className="flex flex-wrap gap-1.5">
            {POST_MODES.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setPostType(m.id)}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  postType === m.id
                    ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--accent)] font-semibold"
                    : "border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
        )}

        {repostTarget && (
          <div className="rounded-xl border border-[var(--border)] p-3 text-xs space-y-1 opacity-85">
            <div className="flex items-center gap-1.5 font-semibold text-[var(--text-primary)]">
              <Repeat2 className="h-3.5 w-3.5 text-[var(--accent)]" />
              <span>Reposting {repostTarget.author.full_name}</span>
            </div>
            <p className="text-[var(--text-secondary)] line-clamp-2">{repostTarget.content}</p>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-600 dark:text-rose-300">
            {error}
          </div>
        )}

        <div className="space-y-3">
          {postType !== "text" && postType !== "repost" && (
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={
                postType === "poll"
                  ? "Poll headline (optional)..."
                  : postType === "achievement"
                  ? "Milestone title..."
                  : "Headline or project title..."
              }
              className="w-full rounded-xl border border-[var(--border)] bg-transparent px-3.5 py-2 text-sm font-medium text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
            />
          )}

          {/* Formatting helpers */}
          <div className="flex items-center gap-2 text-[11px] text-[var(--text-secondary)]">
            <button
              type="button"
              onClick={() => setContent((c) => `${c} **bold**`.trimStart())}
              className="rounded border border-[var(--border)] px-2 py-0.5 font-bold hover:text-[var(--text-primary)] cursor-pointer"
            >
              B
            </button>
            <button
              type="button"
              onClick={() => setContent((c) => `${c} _italic_`.trimStart())}
              className="rounded border border-[var(--border)] px-2 py-0.5 italic hover:text-[var(--text-primary)] cursor-pointer"
            >
              I
            </button>
            <button
              type="button"
              onClick={() => setContent((c) => `${c} #`.trimStart())}
              className="rounded border border-[var(--border)] px-2 py-0.5 hover:text-[var(--text-primary)] cursor-pointer"
            >
              #Tag
            </button>
            <button
              type="button"
              onClick={() => setContent((c) => `${c} @`.trimStart())}
              className="rounded border border-[var(--border)] px-2 py-0.5 hover:text-[var(--text-primary)] cursor-pointer"
            >
              @Mention
            </button>
          </div>

          <textarea
            rows={4}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Share insights, engineering builds, learning goals, or ask for constructive review..."
            className="w-full rounded-xl border border-[var(--border)] bg-transparent p-3.5 text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
          />

          {/* Mode-Specific Structured Fields */}
          {postType === "project_showcase" && (
            <div className="rounded-xl border border-[var(--border)] p-4 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                <Code2 className="h-4 w-4 text-[var(--accent)]" />
                <span>Project Showcase Metadata</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <input
                  type="text"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  placeholder="Project Name"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="text"
                  value={completionStatus}
                  onChange={(e) => setCompletionStatus(e.target.value)}
                  placeholder="Status (e.g. Live v1.0, MVP)"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="text"
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                  placeholder="GitHub Repo URL (https://github.com/...)"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="text"
                  value={liveDemoUrl}
                  onChange={(e) => setLiveDemoUrl(e.target.value)}
                  placeholder="Live Demo URL (optional)"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
              </div>
              <input
                type="text"
                value={techStackText}
                onChange={(e) => setTechStackText(e.target.value)}
                placeholder="Tech Stack (comma separated: React, FastAPI, PostgreSQL)"
                className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
              />
              <input
                type="text"
                value={contributorsText}
                onChange={(e) => setContributorsText(e.target.value)}
                placeholder="Contributors (optional, comma separated)"
                className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
              />
            </div>
          )}

          {postType === "collaboration" && (
            <div className="rounded-xl border border-[var(--border)] p-4 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                <Users className="h-4 w-4 text-[var(--accent)]" />
                <span>Collaboration & Team Recruitment</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <input
                  type="text"
                  value={collabTitle}
                  onChange={(e) => setCollabTitle(e.target.value)}
                  placeholder="Project / Hackathon Title"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <select
                  value={collabType}
                  onChange={(e) => setCollabType(e.target.value as typeof collabType)}
                  className="lumina-elevated rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-primary)]"
                >
                  <option value="hackathon">Hackathon</option>
                  <option value="academic">Academic Project</option>
                  <option value="research">Research Paper / Lab</option>
                  <option value="open_source">Open Source</option>
                  <option value="startup">Startup Idea</option>
                </select>
                <input
                  type="text"
                  value={collabSkills}
                  onChange={(e) => setCollabSkills(e.target.value)}
                  placeholder="Required Skills (React, PyTorch...)"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="text"
                  value={collabRoles}
                  onChange={(e) => setCollabRoles(e.target.value)}
                  placeholder="Open Roles (Frontend Lead, ML Engineer)"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="number"
                  min={2}
                  max={20}
                  value={collabTeamSize}
                  onChange={(e) => setCollabTeamSize(Number(e.target.value) || 4)}
                  placeholder="Team Size"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="date"
                  value={collabDeadline}
                  onChange={(e) => setCollabDeadline(e.target.value)}
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
              </div>
            </div>
          )}

          {postType === "skill_exchange" && (
            <div className="rounded-xl border border-[var(--border)] p-4 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                <Sparkles className="h-4 w-4 text-[var(--accent)]" />
                <span>Peer-to-Peer Skill Exchange</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <input
                  type="text"
                  value={teachSkills}
                  onChange={(e) => setTeachSkills(e.target.value)}
                  placeholder="Skills you can teach (e.g. FastAPI, SQL)"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="text"
                  value={learnSkills}
                  onChange={(e) => setLearnSkills(e.target.value)}
                  placeholder="Skills you want to learn (e.g. React, Docker)"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
                <select
                  value={sxLevel}
                  onChange={(e) => setSxLevel(e.target.value as typeof sxLevel)}
                  className="lumina-elevated rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-primary)]"
                >
                  <option value="beginner">Beginner friendly</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
                <select
                  value={sxContact}
                  onChange={(e) => setSxContact(e.target.value as typeof sxContact)}
                  className="lumina-elevated rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-primary)]"
                >
                  <option value="lumina_messages">Lumina Messages</option>
                  <option value="scheduled_call">Scheduled Sync</option>
                  <option value="async_review">Async Code Review</option>
                </select>
              </div>
              <input
                type="text"
                value={sxAvailability}
                onChange={(e) => setSxAvailability(e.target.value)}
                placeholder="Availability (e.g. Weekday evenings)"
                className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
              />
            </div>
          )}

          {postType === "achievement" && (
            <div className="rounded-xl border border-[var(--border)] p-4 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                <Award className="h-4 w-4 text-[var(--accent)]" />
                <span>Career Journey Milestone (Opt-in Share)</span>
              </div>
              {milestones.length > 0 && (
                <div className="space-y-1">
                  <span className="text-[11px] text-[var(--text-secondary)]">
                    Import directly from your verified Lumina milestones:
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {milestones.slice(0, 6).map((ms) => (
                      <button
                        key={ms.source_id}
                        type="button"
                        onClick={() => applyMilestone(ms)}
                        className="rounded-full border border-[var(--border)] px-2.5 py-1 text-[11px] text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
                      >
                        + {ms.title}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <select
                  value={milestoneCategory}
                  onChange={(e) => setMilestoneCategory(e.target.value)}
                  className="lumina-elevated rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-primary)]"
                >
                  <option value="hackathon_achievement">Hackathon Achievement</option>
                  <option value="course_completed">Completed Course</option>
                  <option value="certification">New Certification</option>
                  <option value="internship">Internship Announcement</option>
                  <option value="placement">Placement Achievement</option>
                  <option value="skill_assessment">Skill Verification</option>
                </select>
                <input
                  type="text"
                  value={milestoneIssuer}
                  onChange={(e) => setMilestoneIssuer(e.target.value)}
                  placeholder="Issuer / Organization"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
              </div>
            </div>
          )}

          {postType === "feedback_request" && (
            <div className="rounded-xl border border-[var(--border)] p-4 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                <MessageSquarePlus className="h-4 w-4 text-[var(--accent)]" />
                <span>Constructive Feedback Request</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <select
                  value={fbCategory}
                  onChange={(e) => setFbCategory(e.target.value as typeof fbCategory)}
                  className="lumina-elevated rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-primary)]"
                >
                  <option value="resume">Resume Structure</option>
                  <option value="github_project">GitHub Project</option>
                  <option value="portfolio">Portfolio Website</option>
                  <option value="academic_project">Academic Project</option>
                  <option value="professional_dev">Professional Development</option>
                </select>
                <input
                  type="text"
                  value={fbTargetUrl}
                  onChange={(e) => setFbTargetUrl(e.target.value)}
                  placeholder="Target Link (GitHub / Portfolio URL)"
                  className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                />
              </div>
            </div>
          )}

          {postType === "poll" && (
            <div className="rounded-xl border border-[var(--border)] p-4 space-y-2">
              <span className="text-xs font-semibold text-[var(--text-primary)]">Poll Options</span>
              {pollOptions.map((opt, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="text"
                    value={opt}
                    onChange={(e) =>
                      setPollOptions((prev) =>
                        prev.map((item, i) => (i === idx ? e.target.value : item))
                      )
                    }
                    placeholder={`Option ${idx + 1}`}
                    className="flex-1 rounded-lg border border-[var(--border)] bg-transparent px-3 py-1.5 text-xs text-[var(--text-primary)]"
                  />
                  {pollOptions.length > 2 && (
                    <button
                      type="button"
                      onClick={() =>
                        setPollOptions((prev) => prev.filter((_, i) => i !== idx))
                      }
                      className="text-[var(--text-secondary)] hover:text-rose-500 cursor-pointer"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              ))}
              {pollOptions.length < 6 && (
                <button
                  type="button"
                  onClick={() => setPollOptions((prev) => [...prev, ""])}
                  className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent)] cursor-pointer"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Add Option</span>
                </button>
              )}
            </div>
          )}

          {/* External Link + Preview */}
          <div className="flex items-center gap-2">
            <div className="relative flex-1">
              <Link2 className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[var(--text-secondary)]" />
              <input
                type="url"
                value={linkUrl}
                onChange={(e) => setLinkUrl(e.target.value)}
                placeholder="Attach external link (https://...)"
                className="w-full rounded-xl border border-[var(--border)] bg-transparent pl-8 pr-3 py-1.5 text-xs text-[var(--text-primary)]"
              />
            </div>
            {linkUrl.trim() && (
              <button
                type="button"
                onClick={() => void handlePreviewLink()}
                className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] cursor-pointer"
              >
                Preview Link
              </button>
            )}
          </div>
          {linkPreview && (
            <div className="rounded-xl border border-[var(--border)] p-3 text-xs">
              <div className="font-semibold text-[var(--text-primary)]">{linkPreview.title}</div>
              <div className="text-[var(--text-secondary)]">{linkPreview.domain}</div>
            </div>
          )}

          {/* Verified Evidence Selector (Feature 1) */}
          <div className="space-y-2">
            <button
              type="button"
              onClick={() => setShowEvidencePicker((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent)] cursor-pointer"
            >
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
              <span>Attach Verified Evidence ({selectedEvidence.length})</span>
            </button>

            {showEvidencePicker && (
              <div className="rounded-xl border border-[var(--border)] p-3 space-y-2 max-h-44 overflow-y-auto">
                {evidenceOptions.length === 0 ? (
                  <p className="text-xs text-[var(--text-secondary)]">
                    No verified evidence items found on your profile yet. Add projects or assessments in Profile → Evidence.
                  </p>
                ) : (
                  evidenceOptions.map((item) => {
                    const checked = selectedEvidence.some(
                      (s) => s.source_id === item.source_id
                    );
                    return (
                      <label
                        key={`${item.source_kind}-${item.source_id}`}
                        className="flex items-center justify-between gap-2 text-xs cursor-pointer hover:bg-[var(--surface)] rounded-lg p-1.5"
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() => {
                              setSelectedEvidence((prev) =>
                                checked
                                  ? prev.filter((x) => x.source_id !== item.source_id)
                                  : prev.length >= 6
                                  ? prev
                                  : [...prev, { source_kind: item.source_kind, source_id: item.source_id }]
                              );
                            }}
                          />
                          <div className="min-w-0">
                            <div className="font-medium text-[var(--text-primary)] truncate">
                              {item.title}
                            </div>
                            {item.subtitle && (
                              <div className="text-[11px] text-[var(--text-secondary)] truncate">
                                {item.subtitle}
                              </div>
                            )}
                          </div>
                        </div>
                        <span className="font-mono text-[10px] uppercase px-2 py-0.5 rounded-full border border-[var(--border)] shrink-0">
                          {item.verification_tier}
                        </span>
                      </label>
                    );
                  })
                )}
              </div>
            )}
          </div>

          {/* Media Upload */}
          {media.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {media.map((m) => (
                <span
                  key={m.id}
                  className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] px-3 py-1 text-xs"
                >
                  <span>{m.original_filename}</span>
                  <button
                    type="button"
                    onClick={() => setMedia((prev) => prev.filter((x) => x.id !== m.id))}
                    className="cursor-pointer"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          )}

          {uploadPct !== null && (
            <div className="space-y-1">
              <div className="text-[11px] text-[var(--text-secondary)]">Uploading: {uploadPct}%</div>
              <div className="h-1.5 w-full rounded-full bg-[var(--border)] overflow-hidden">
                <div className="h-full bg-[var(--accent)]" style={{ width: `${uploadPct}%` }} />
              </div>
            </div>
          )}
        </div>

        {/* Footer Controls */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-3">
          <div className="flex items-center gap-2">
            <input
              ref={fileInputRef}
              type="file"
              className="hidden"
              accept="image/*,video/mp4,video/webm,.pdf,.docx,.txt"
              onChange={handleFileSelect}
            />
            {!editingPost && (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-primary)] hover:bg-[var(--surface)] cursor-pointer"
              >
                <Paperclip className="h-3.5 w-3.5" />
                <span>Media / Doc</span>
              </button>
            )}
            <select
              aria-label="Post audience visibility"
              value={visibility}
              onChange={(e) => setVisibility(e.target.value as SocialVisibility)}
              className="lumina-elevated rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-xs text-[var(--text-primary)]"
            >
              <option value="public">Public (Platform)</option>
              <option value="connections">Connections Only</option>
              <option value="institution">Campus / Institution</option>
              <option value="private">Private (Only Me)</option>
            </select>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={submitting}
              onClick={() => void handleSubmit(true)}
              className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer disabled:opacity-50"
            >
              <Briefcase className="h-3.5 w-3.5" />
              <span>Save Draft</span>
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => void handleSubmit(false)}
              className="rounded-lg bg-[var(--accent)] px-4 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer disabled:opacity-50"
            >
              {submitting ? "Publishing..." : editingPost ? "Save Changes" : "Publish"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
