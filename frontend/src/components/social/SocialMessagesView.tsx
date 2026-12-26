import { useCallback, useEffect, useRef, useState } from "react";
import {
  Archive,
  ArrowLeft,
  Ban,
  BellOff,
  Check,
  CheckCheck,
  Edit2,
  Flag,
  Paperclip,
  Reply,
  Search,
  Send,
  Smile,
  Trash2,
  X,
} from "lucide-react";
import { api } from "../../api/service";
import { resolveApiAssetUrl } from "../../api/client";
import type {
  SocialConversation,
  SocialMediaAttachment,
  SocialMessage,
} from "../../api/types";
import { getStudentInitials } from "../../navigation/studentNavigation";
import { socialSocket } from "../../services/socialSocket";
import { SocialAuthorizedMedia } from "./SocialAuthorizedMedia";

const QUICK_EMOJIS = ["👍", "❤️", "🎉", "🔥", "💡"];

interface SocialMessagesViewProps {
  token: string;
  currentUserId: string;
  initialPeerId?: string | null;
  onClearInitialPeer?: () => void;
  onOpenProfile: (studentId: string) => void;
}

export function SocialMessagesView({
  token,
  currentUserId,
  initialPeerId,
  onClearInitialPeer,
  onOpenProfile,
}: SocialMessagesViewProps) {
  const [conversations, setConversations] = useState<SocialConversation[]>([]);
  const [boxFilter, setBoxFilter] = useState<"inbox" | "requests" | "archived">("inbox");
  const [searchQuery, setSearchQuery] = useState("");
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<SocialMessage[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [loadingConvs, setLoadingConvs] = useState(true);
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [composerText, setComposerText] = useState("");
  const [pendingAttachments, setPendingAttachments] = useState<SocialMediaAttachment[]>([]);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [replyTo, setReplyTo] = useState<SocialMessage | null>(null);
  const [editingMsg, setEditingMsg] = useState<SocialMessage | null>(null);
  const [peerTyping, setPeerTyping] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mobileShowThread, setMobileShowThread] = useState(false);
  const typingTimerRef = useRef<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadConversations = useCallback(async () => {
    try {
      const list = await api.getSocialConversations(boxFilter === "archived", token);
      setConversations(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversations.");
    } finally {
      setLoadingConvs(false);
    }
  }, [boxFilter, token]);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (!initialPeerId) return;
    api
      .openSocialConversation(initialPeerId, token)
      .then((conv) => {
        setActiveConvId(conv.id);
        setMobileShowThread(true);
        void loadConversations();
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Cannot start chat."))
      .finally(() => {
        onClearInitialPeer?.();
      });
  }, [initialPeerId, token, loadConversations, onClearInitialPeer]);

  const loadThread = useCallback(
    async (convId: string, cursor?: string) => {
      setLoadingMsgs(true);
      try {
        const page = await api.getSocialMessages(convId, cursor, token);
        if (cursor) {
          setMessages((prev) => [...page.messages, ...prev]);
        } else {
          setMessages(page.messages);
        }
        setNextCursor(page.next_cursor ?? null);
        setHasMore(page.has_more);
        const latest = page.messages[page.messages.length - 1];
        await api.markSocialConversationRead(convId, latest?.id, token).catch(() => undefined);
        setConversations((prev) =>
          prev.map((c) => (c.id === convId ? { ...c, unread_count: 0 } : c))
        );
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to load message history.");
      } finally {
        setLoadingMsgs(false);
      }
    },
    [token]
  );

  useEffect(() => {
    if (activeConvId) {
      void loadThread(activeConvId);
    } else {
      setMessages([]);
    }
  }, [activeConvId, loadThread]);

  // Real-time WebSocket subscription
  useEffect(() => {
    socialSocket.connect(token);
    const unsub = socialSocket.subscribe((event) => {
      const payload = event.payload || {};
      if (event.type === "message.created") {
        const convId = String(payload.conversation_id || "");
        const msg = payload.message as SocialMessage | undefined;
        if (!msg) return;
        if (convId === activeConvId) {
          setMessages((prev) => {
            if (
              prev.some(
                (m) =>
                  m.id === msg.id ||
                  (msg.client_message_id && m.client_message_id === msg.client_message_id)
              )
            ) {
              return prev;
            }
            return [...prev, msg];
          });
          if (msg.sender_id !== currentUserId) {
            api.markSocialConversationRead(convId, msg.id, token).catch(() => undefined);
          }
          setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
        }
        void loadConversations();
      } else if (event.type === "message.updated") {
        const msg = payload.message as SocialMessage | undefined;
        if (!msg) return;
        setMessages((prev) => prev.map((m) => (m.id === msg.id ? msg : m)));
      } else if (event.type === "message.deleted") {
        const msgId = String(payload.message_id || "");
        setMessages((prev) =>
          prev.map((m) =>
            m.id === msgId
              ? { ...m, deleted_for_everyone: true, body: "This message was deleted.", attachments: [] }
              : m
          )
        );
      } else if (event.type === "conversation.read") {
        const convId = String(payload.conversation_id || "");
        if (convId === activeConvId) {
          setMessages((prev) =>
            prev.map((m) =>
              m.sender_id === currentUserId ? { ...m, read_by_recipient: true } : m
            )
          );
        }
      } else if (event.type === "typing") {
        const convId = String(payload.conversation_id || "");
        if (convId === activeConvId) {
          setPeerTyping(payload.is_typing ? String(payload.user_id || "") : null);
        }
      }
    });
    return () => unsub();
  }, [activeConvId, currentUserId, token, loadConversations]);

  const activeConversation = conversations.find((c) => c.id === activeConvId) ?? null;

  const filteredConversations = conversations.filter((conv) => {
    if (boxFilter === "requests" && !conv.is_request_for_me) return false;
    if (boxFilter === "inbox" && (conv.archived || conv.is_request_for_me)) return false;
    if (boxFilter === "archived" && !conv.archived) return false;
    if (searchQuery.trim()) {
      return conv.peer.full_name.toLowerCase().includes(searchQuery.trim().toLowerCase());
    }
    return true;
  });

  function emitTyping(isTyping: boolean) {
    if (!activeConvId) return;
    socialSocket.sendEvent({
      type: "typing",
      conversation_id: activeConvId,
      is_typing: isTyping,
    });
  }

  async function handleFilePick(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setUploadProgress(0);
    setError(null);
    try {
      const uploaded = await api.uploadSocialMediaWithProgress(file, token, (pct) =>
        setUploadProgress(pct)
      );
      setPendingAttachments((prev) => [...prev, uploaded]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploadProgress(null);
    }
  }

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!activeConvId) return;
    const text = composerText.trim();
    if (editingMsg) {
      if (!text) return;
      try {
        const updated = await api.editSocialMessage(editingMsg.id, text, token);
        setMessages((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
        setEditingMsg(null);
        setComposerText("");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to edit message.");
      }
      return;
    }

    if (!text && pendingAttachments.length === 0) return;
    const clientMsgId =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `${Date.now()}-${Math.random()}`;
    const attachmentIds = pendingAttachments.map((a) => a.id);

    setComposerText("");
    setPendingAttachments([]);
    emitTyping(false);

    try {
      const created = await api.sendSocialMessage(
        activeConvId,
        {
          body: text,
          reply_to_message_id: replyTo?.id ?? null,
          attachment_ids: attachmentIds,
          client_message_id: clientMsgId,
        },
        token
      );
      setReplyTo(null);
      setMessages((prev) =>
        prev.some((m) => m.id === created.id) ? prev : [...prev, created]
      );
      void loadConversations();
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Message could not be sent.");
    }
  }

  async function handleMessageReaction(messageId: string, emoji: string) {
    try {
      const updated = await api.reactSocialMessage(messageId, emoji, token);
      setMessages((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
    } catch {
      // Ignore transient failures
    }
  }

  async function handleDeleteMessage(messageId: string, scope: "self" | "everyone") {
    try {
      await api.deleteSocialMessage(messageId, scope, token);
      if (scope === "self") {
        setMessages((prev) => prev.filter((m) => m.id !== messageId));
      } else {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === messageId
              ? { ...m, deleted_for_everyone: true, body: "This message was deleted.", attachments: [] }
              : m
          )
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  async function handleConversationDecision(decision: "accept" | "decline") {
    if (!activeConvId) return;
    await api.decideSocialMessageRequest(activeConvId, decision, token);
    if (decision === "decline") {
      setActiveConvId(null);
      setMobileShowThread(false);
    }
    await loadConversations();
    if (decision === "accept") {
      await loadThread(activeConvId);
    }
  }

  async function handleBlockPeer() {
    if (!activeConversation) return;
    await api.blockSocialUser(activeConversation.peer.id, token);
    setActiveConvId(null);
    setMobileShowThread(false);
    await loadConversations();
  }

  return (
    <div className="rounded-2xl border border-[var(--border)] overflow-hidden grid grid-cols-1 md:grid-cols-10 min-h-[560px] max-h-[75vh]">
      {/* Left 30% Panel: Conversations */}
      <div
        className={`md:col-span-3 border-r border-[var(--border)] flex flex-col min-h-0 ${
          mobileShowThread ? "hidden md:flex" : "flex"
        }`}
      >
        <div className="p-3 border-b border-[var(--border)] space-y-2.5">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[var(--text-secondary)]" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search conversations..."
              className="w-full rounded-lg border border-[var(--border)] bg-transparent pl-8 pr-2.5 py-1.5 text-xs text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
            />
          </div>
          <div className="flex gap-1 text-[11px]">
            {(["inbox", "requests", "archived"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setBoxFilter(tab)}
                className={`flex-1 rounded-md py-1 font-medium capitalize transition-colors cursor-pointer ${
                  boxFilter === tab
                    ? "bg-[var(--accent)] text-white"
                    : "border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {tab}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto divide-y divide-[var(--border)]">
          {loadingConvs ? (
            <div className="p-6 text-center text-xs text-[var(--text-secondary)]">Loading...</div>
          ) : filteredConversations.length === 0 ? (
            <div className="p-6 text-center text-xs text-[var(--text-secondary)]">
              No conversations in {boxFilter}. Connect with peers in My Network to message!
            </div>
          ) : (
            filteredConversations.map((conv) => {
              const avatarSrc = resolveApiAssetUrl(conv.peer.profile_picture_url ?? null);
              const isSelected = conv.id === activeConvId;
              return (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => {
                    setActiveConvId(conv.id);
                    setMobileShowThread(true);
                  }}
                  className={`w-full text-left p-3 flex items-center gap-2.5 transition-colors hover:bg-[var(--surface)] cursor-pointer ${
                    isSelected ? "bg-[var(--accent)]/10" : ""
                  }`}
                >
                  <div className="relative h-10 w-10 shrink-0 rounded-full border border-[var(--border)] overflow-hidden flex items-center justify-center bg-[var(--surface)] text-xs font-semibold text-[var(--text-primary)]">
                    {avatarSrc ? (
                      <img src={avatarSrc} alt={conv.peer.full_name} className="h-full w-full object-cover" />
                    ) : (
                      getStudentInitials(conv.peer.full_name)
                    )}
                    {conv.peer.is_online && (
                      <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full bg-emerald-500 ring-2 ring-[var(--bg2)]" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-xs font-semibold text-[var(--text-primary)] truncate">
                        {conv.peer.full_name}
                      </span>
                      {conv.unread_count > 0 && (
                        <span className="inline-flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[var(--accent)] px-1 text-[10px] font-bold text-white">
                          {conv.unread_count}
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-[var(--text-secondary)] truncate">
                      {conv.last_message?.body ||
                        (conv.is_request_for_me ? "Message request" : "Start conversation")}
                    </p>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </div>

      {/* Right 70% Panel: Active Conversation */}
      <div
        className={`md:col-span-7 flex flex-col min-h-0 ${
          !mobileShowThread ? "hidden md:flex" : "flex"
        }`}
      >
        {!activeConversation ? (
          <div className="flex-1 flex flex-col items-center justify-center p-8 text-center text-sm text-[var(--text-secondary)]">
            <p>Select a conversation or open a chat from My Network.</p>
          </div>
        ) : (
          <>
            {/* Thread Header */}
            <div className="flex items-center justify-between gap-3 border-b border-[var(--border)] px-4 py-3">
              <div className="flex items-center gap-2.5 min-w-0">
                <button
                  type="button"
                  onClick={() => setMobileShowThread(false)}
                  aria-label="Back to conversations"
                  className="md:hidden rounded-lg p-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  <ArrowLeft className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => onOpenProfile(activeConversation.peer.id)}
                  className="text-left min-w-0 cursor-pointer"
                >
                  <div className="text-sm font-semibold text-[var(--text-primary)] truncate hover:underline">
                    {activeConversation.peer.full_name}
                  </div>
                  <div className="text-[11px] text-[var(--text-secondary)]">
                    {peerTyping
                      ? "Typing..."
                      : activeConversation.peer.is_online
                      ? "Online"
                      : activeConversation.peer.university || "Offline"}
                  </div>
                </button>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={async () => {
                    await api.updateSocialConversationSettings(
                      activeConversation.id,
                      { muted: !activeConversation.muted },
                      token
                    );
                    await loadConversations();
                  }}
                  title={activeConversation.muted ? "Unmute" : "Mute"}
                  className={`rounded-lg border border-[var(--border)] p-1.5 text-xs cursor-pointer ${
                    activeConversation.muted
                      ? "text-[var(--accent)] border-[var(--accent)]"
                      : "text-[var(--text-secondary)]"
                  }`}
                >
                  <BellOff className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await api.updateSocialConversationSettings(
                      activeConversation.id,
                      { archived: !activeConversation.archived },
                      token
                    );
                    setActiveConvId(null);
                    setMobileShowThread(false);
                    await loadConversations();
                  }}
                  title={activeConversation.archived ? "Unarchive" : "Archive"}
                  className="rounded-lg border border-[var(--border)] p-1.5 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <Archive className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await api.submitSocialReport(
                      {
                        target_type: "conversation",
                        target_id: activeConversation.id,
                        reason: "harassment_or_spam",
                      },
                      token
                    );
                    setError("Conversation reported for safety review.");
                  }}
                  title="Report conversation"
                  className="rounded-lg border border-[var(--border)] p-1.5 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <Flag className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => void handleBlockPeer()}
                  title="Block user"
                  className="rounded-lg border border-rose-500/30 p-1.5 text-xs text-rose-500 hover:bg-rose-500/10 cursor-pointer"
                >
                  <Ban className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>

            {activeConversation.is_request_for_me && (
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] bg-[var(--accent)]/10 px-4 py-2.5 text-xs">
                <span className="text-[var(--text-primary)]">
                  {activeConversation.peer.full_name} sent a message request.
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleConversationDecision("accept")}
                    className="rounded-lg bg-[var(--accent)] px-3 py-1 font-semibold text-white cursor-pointer"
                  >
                    Accept
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleConversationDecision("decline")}
                    className="rounded-lg border border-[var(--border)] px-3 py-1 text-[var(--text-secondary)] cursor-pointer"
                  >
                    Decline
                  </button>
                </div>
              </div>
            )}

            {error && (
              <div className="px-4 py-2 text-xs text-rose-500 border-b border-[var(--border)]">
                {error}
              </div>
            )}

            {/* Message History */}
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {hasMore && nextCursor && (
                <div className="text-center">
                  <button
                    type="button"
                    disabled={loadingMsgs}
                    onClick={() => void loadThread(activeConversation.id, nextCursor)}
                    className="rounded-full border border-[var(--border)] px-3 py-1 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                  >
                    Load earlier messages
                  </button>
                </div>
              )}

              {messages.map((msg) => {
                const isMine = msg.sender_id === currentUserId;
                return (
                  <div
                    key={msg.id}
                    className={`group flex flex-col ${isMine ? "items-end" : "items-start"}`}
                  >
                    <div
                      className={`max-w-[82%] rounded-2xl border px-3.5 py-2 text-sm space-y-1.5 ${
                        isMine
                          ? "border-[var(--accent)]/40 bg-[var(--accent)]/12 text-[var(--text-primary)]"
                          : "border-[var(--border)] text-[var(--text-primary)]"
                      }`}
                    >
                      {msg.reply_to && (
                        <div className="rounded-lg border-l-2 border-[var(--accent)] bg-black/5 dark:bg-white/5 px-2 py-1 text-[11px] text-[var(--text-secondary)]">
                          <span className="font-semibold">{msg.reply_to.sender_name}: </span>
                          <span>{msg.reply_to.body}</span>
                        </div>
                      )}

                      {msg.body && (
                        <p className={`whitespace-pre-wrap break-words ${msg.deleted_for_everyone ? "italic text-[var(--text-secondary)]" : ""}`}>
                          {msg.body}
                        </p>
                      )}

                      {msg.attachments.length > 0 && (
                        <SocialAuthorizedMedia items={msg.attachments} token={token} compact />
                      )}

                      {msg.reactions.length > 0 && (
                        <div className="flex flex-wrap gap-1 pt-0.5">
                          {msg.reactions.map((rx) => (
                            <button
                              key={rx.emoji}
                              type="button"
                              onClick={() => void handleMessageReaction(msg.id, rx.emoji)}
                              className={`rounded-full border px-1.5 py-0.5 text-[11px] cursor-pointer ${
                                rx.reacted_by_me
                                  ? "border-[var(--accent)] bg-[var(--accent)]/15"
                                  : "border-[var(--border)]"
                              }`}
                            >
                              {rx.emoji} {rx.count}
                            </button>
                          ))}
                        </div>
                      )}

                      <div className="flex items-center justify-end gap-1.5 text-[10px] text-[var(--text-secondary)]">
                        {msg.edited_at && <span>edited</span>}
                        <span>
                          {new Date(msg.created_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                        {isMine && (
                          msg.read_by_recipient ? (
                            <CheckCheck className="h-3 w-3 text-emerald-500" aria-label="Read" />
                          ) : msg.delivered_at ? (
                            <CheckCheck className="h-3 w-3" aria-label="Delivered" />
                          ) : (
                            <Check className="h-3 w-3" aria-label="Sent" />
                          )
                        )}
                      </div>
                    </div>

                    {!msg.deleted_for_everyone && (
                      <div className="mt-1 hidden group-hover:flex items-center gap-1 text-[11px] text-[var(--text-secondary)]">
                        {QUICK_EMOJIS.slice(0, 3).map((em) => (
                          <button
                            key={em}
                            type="button"
                            onClick={() => void handleMessageReaction(msg.id, em)}
                            className="hover:scale-110 cursor-pointer"
                          >
                            {em}
                          </button>
                        ))}
                        <button
                          type="button"
                          onClick={() => setReplyTo(msg)}
                          title="Reply"
                          className="p-1 hover:text-[var(--text-primary)] cursor-pointer"
                        >
                          <Reply className="h-3 w-3" />
                        </button>
                        {isMine && (
                          <button
                            type="button"
                            onClick={() => {
                              setEditingMsg(msg);
                              setComposerText(msg.body);
                            }}
                            title="Edit"
                            className="p-1 hover:text-[var(--text-primary)] cursor-pointer"
                          >
                            <Edit2 className="h-3 w-3" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => void handleDeleteMessage(msg.id, "self")}
                          title="Delete for me"
                          className="p-1 hover:text-rose-500 cursor-pointer"
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                        {isMine && (
                          <button
                            type="button"
                            onClick={() => void handleDeleteMessage(msg.id, "everyone")}
                            title="Delete for everyone"
                            className="text-[10px] hover:text-rose-500 cursor-pointer"
                          >
                            Unsend
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
              <div ref={bottomRef} />
            </div>

            {/* Composer */}
            <form onSubmit={handleSend} className="border-t border-[var(--border)] p-3 space-y-2">
              {replyTo && (
                <div className="flex items-center justify-between rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs">
                  <span className="truncate text-[var(--text-secondary)]">
                    Replying to: {replyTo.body || "Attachment"}
                  </span>
                  <button type="button" onClick={() => setReplyTo(null)} className="cursor-pointer">
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}

              {editingMsg && (
                <div className="flex items-center justify-between rounded-lg border border-[var(--accent)]/40 px-3 py-1.5 text-xs">
                  <span className="text-[var(--accent)]">Editing message</span>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingMsg(null);
                      setComposerText("");
                    }}
                    className="cursor-pointer"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}

              {pendingAttachments.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {pendingAttachments.map((att) => (
                    <span
                      key={att.id}
                      className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-2.5 py-1 text-[11px]"
                    >
                      <span className="truncate max-w-[140px]">{att.original_filename}</span>
                      <button
                        type="button"
                        onClick={() =>
                          setPendingAttachments((prev) => prev.filter((x) => x.id !== att.id))
                        }
                        className="cursor-pointer"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>
              )}

              {uploadProgress !== null && (
                <div className="h-1.5 w-full rounded-full bg-[var(--border)] overflow-hidden">
                  <div
                    className="h-full bg-[var(--accent)] transition-all"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              )}

              <div className="flex items-center gap-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  className="hidden"
                  accept="image/*,video/mp4,video/webm,.pdf,.docx,.txt"
                  onChange={handleFilePick}
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  title="Attach image, video, or document"
                  className="rounded-lg border border-[var(--border)] p-2 text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <Paperclip className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setComposerText((prev) => `${prev} 😊`)}
                  title="Insert emoji"
                  className="rounded-lg border border-[var(--border)] p-2 text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <Smile className="h-4 w-4" />
                </button>
                <input
                  type="text"
                  value={composerText}
                  onChange={(e) => {
                    setComposerText(e.target.value);
                    emitTyping(true);
                    if (typingTimerRef.current) window.clearTimeout(typingTimerRef.current);
                    typingTimerRef.current = window.setTimeout(() => emitTyping(false), 1800);
                  }}
                  placeholder={editingMsg ? "Update message..." : "Write a message..."}
                  className="flex-1 rounded-xl border border-[var(--border)] bg-transparent px-3 py-2 text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent)]"
                />
                <button
                  type="submit"
                  aria-label="Send message"
                  className="inline-flex items-center gap-1 rounded-xl bg-[var(--accent)] px-3.5 py-2 text-xs font-semibold text-white hover:opacity-90 cursor-pointer"
                >
                  <Send className="h-4 w-4" />
                </button>
              </div>
            </form>
          </>
        )}
      </div>
    </div>
  );
}
