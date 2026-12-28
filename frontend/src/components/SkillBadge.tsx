import type { ReactNode } from "react";
import { BadgeCheck, AlertCircle, HelpCircle } from "lucide-react";
import type { VerificationTier } from "../api";

const tierStyles: Record<VerificationTier, string> = {
  verified: "bg-[var(--success-bg)] text-[var(--success)] border-[var(--success)]/30",
  partially_verified: "bg-[var(--warning-bg)] text-[var(--warning)] border-[var(--warning)]/30",
  unverified: "bg-[var(--surface)] text-[var(--text-muted)] border-[var(--border)]",
};

const tierIcons: Record<VerificationTier, ReactNode> = {
  verified: <BadgeCheck className="h-3 w-3 text-[var(--success)] shrink-0" aria-hidden="true" />,
  partially_verified: <AlertCircle className="h-3 w-3 text-[var(--warning)] shrink-0" aria-hidden="true" />,
  unverified: <HelpCircle className="h-3 w-3 text-[var(--text-muted)] shrink-0" aria-hidden="true" />,
};

export function SkillBadge({ name, tier }: { name?: string; tier: VerificationTier }) {
  const displayLabel = name || tier.replace("_", " ");
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[11px] tracking-wide uppercase transition-colors ${tierStyles[tier]}`}
    >
      {tierIcons[tier]}
      <span>{displayLabel}</span>
    </span>
  );
}
