import { useEffect, useRef, useState } from "react";
import { Bell, CheckCheck } from "lucide-react";
import { api } from "../../api/service";
import type { SocialNotificationItem } from "../../api/types";
import { socialSocket } from "../../services/socialSocket";

interface SocialNotificationsBellProps {
  token: string;
  isDarkMode: boolean;
  onNavigatePath?: (path: string) => void;
}

export function SocialNotificationsBell({
  token,
  isDarkMode,
  onNavigatePath,
}: SocialNotificationsBellProps) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<SocialNotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!token) return;
    let active = true;
    api
      .getSocialNotifications(token)
      .then((res) => {
        if (!active) return;
        setItems(res.items);
        setUnreadCount(res.unread_count);
      })
      .catch(() => undefined);

    socialSocket.connect(token);
    const unsub = socialSocket.subscribe((event) => {
      if (event.type === "notification.created" && event.payload) {
        const incoming = event.payload as unknown as SocialNotificationItem;
        setItems((prev) => {
          if (prev.some((p) => p.id === incoming.id)) return prev;
          return [incoming, ...prev].slice(0, 40);
        });
        setUnreadCount((prev) => prev + 1);
      }
    });

    return () => {
      active = false;
      unsub();
    };
  }, [token]);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    if (open) {
      document.addEventListener("mousedown", handleOutside);
    }
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [open]);

  async function handleReadOne(notif: SocialNotificationItem) {
    if (!notif.is_read) {
      setItems((prev) =>
        prev.map((item) => (item.id === notif.id ? { ...item, is_read: true } : item))
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
      api.markSocialNotificationRead(notif.id, token).catch(() => undefined);
    }
    if (notif.action_url && onNavigatePath) {
      onNavigatePath(notif.action_url.split("?")[0]);
      setOpen(false);
    }
  }

  async function handleMarkAllRead() {
    setItems((prev) => prev.map((item) => ({ ...item, is_read: true })));
    setUnreadCount(0);
    await api.markAllSocialNotificationsRead(token).catch(() => undefined);
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-label="Social notifications"
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className={`relative inline-flex h-8 w-8 items-center justify-center rounded-full border transition-colors cursor-pointer ${
          isDarkMode
            ? "border-[#303030] bg-[#050505] text-[#E8E6E3] hover:bg-[#120D0A]"
            : "border-[#955025]/40 bg-[#FFFFFF]/90 text-[#2B1A14] hover:bg-[#F8F3EE]"
        }`}
      >
        <Bell className="h-4 w-4" />
        {unreadCount > 0 && (
          <span className="absolute -right-0.5 -top-0.5 inline-flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#B4532A] px-1 text-[10px] font-bold text-white">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          role="menu"
          className="lumina-elevated absolute right-0 mt-2 w-80 sm:w-96 rounded-xl border border-[var(--border)] shadow-xl z-50 overflow-hidden"
        >
          <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-2.5">
            <span className="text-xs font-semibold uppercase tracking-wider text-[var(--text-primary)]">
              Notifications
            </span>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={() => void handleMarkAllRead()}
                className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--accent)] hover:underline cursor-pointer"
              >
                <CheckCheck className="h-3.5 w-3.5" />
                <span>Mark all read</span>
              </button>
            )}
          </div>
          <div className="max-h-80 overflow-y-auto divide-y divide-[var(--border)]">
            {items.length === 0 ? (
              <div className="px-4 py-8 text-center text-xs text-[var(--text-secondary)]">
                You are all caught up.
              </div>
            ) : (
              items.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => void handleReadOne(n)}
                  className={`w-full text-left px-4 py-3 transition-colors hover:bg-[var(--surface)] cursor-pointer ${
                    n.is_read ? "opacity-75" : "bg-[var(--accent)]/5"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-semibold text-[var(--text-primary)]">
                      {n.title}
                    </span>
                    {!n.is_read && (
                      <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-[var(--accent)]" />
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-[var(--text-secondary)] line-clamp-2">
                    {n.body}
                  </p>
                  <span className="mt-1 block text-[10px] text-[var(--text-secondary)]">
                    {new Date(n.created_at).toLocaleString()}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
