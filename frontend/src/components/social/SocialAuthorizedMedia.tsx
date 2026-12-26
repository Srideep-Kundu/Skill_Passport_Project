import { Download, FileText } from "lucide-react";
import { resolveApiAssetUrl } from "../../api/client";
import type { SocialMediaAttachment } from "../../api/types";

interface SocialAuthorizedMediaProps {
  items: SocialMediaAttachment[];
  token: string;
  compact?: boolean;
}

export function SocialAuthorizedMedia({
  items,
  token,
  compact = false,
}: SocialAuthorizedMediaProps) {
  if (!items.length) return null;

  const authUrl = (path: string) => {
    const base = resolveApiAssetUrl(path) || path;
    const sep = base.includes("?") ? "&" : "?";
    return `${base}${sep}token=${encodeURIComponent(token)}`;
  };

  return (
    <div className={`grid gap-2 ${items.length > 1 && !compact ? "sm:grid-cols-2" : "grid-cols-1"}`}>
      {items.map((media) => {
        const src = authUrl(media.download_url);
        if (media.media_kind === "image") {
          return (
            <div
              key={media.id}
              className="overflow-hidden rounded-xl border border-[var(--border)] bg-black/5 dark:bg-white/5"
            >
              <img
                src={src}
                alt={media.original_filename}
                loading="lazy"
                className={`w-full object-cover ${compact ? "max-h-48" : "max-h-80"}`}
              />
            </div>
          );
        }
        if (media.media_kind === "video") {
          return (
            <div
              key={media.id}
              className="overflow-hidden rounded-xl border border-[var(--border)] bg-black/80"
            >
              <video
                src={src}
                controls
                preload="metadata"
                className={`w-full ${compact ? "max-h-52" : "max-h-80"}`}
              />
            </div>
          );
        }
        return (
          <a
            key={media.id}
            href={src}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] px-3.5 py-2.5 text-xs hover:bg-[var(--surface)] transition-colors"
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <FileText className="h-4 w-4 shrink-0 text-[var(--accent)]" />
              <div className="min-w-0">
                <div className="font-medium text-[var(--text-primary)] truncate">
                  {media.original_filename}
                </div>
                <div className="text-[11px] text-[var(--text-secondary)]">
                  {(media.size_bytes / 1024).toFixed(1)} KB
                </div>
              </div>
            </div>
            <Download className="h-4 w-4 shrink-0 text-[var(--text-secondary)]" />
          </a>
        );
      })}
    </div>
  );
}
