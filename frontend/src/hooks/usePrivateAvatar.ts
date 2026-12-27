import { useEffect, useState } from "react";

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000"
).replace(/\/+$/, "");

const MAX_AVATAR_BYTES = 2 * 1024 * 1024;

const ALLOWED_IMAGE_TYPES = new Set([
  "image/png",
  "image/jpeg",
  "image/webp",
]);

interface AvatarResult {
  requestKey: string;
  token: string;
  url: string;
}

export function usePrivateAvatar(
  avatarReference: string | null | undefined,
  token: string | null | undefined,
  accountId?: string,
): string | null {
  const [result, setResult] =
    useState<AvatarResult | null>(null);

  const endpoint = accountId
    ? `/auth/profiles/${encodeURIComponent(accountId)}/avatar`
    : "/auth/me/avatar";

  const requestKey = `${endpoint}:${avatarReference ?? ""}`;

  useEffect(() => {
    if (!token || !avatarReference) return;

    if (!avatarReference.startsWith("/uploads/avatars/")) {
      return;
    }

    const controller = new AbortController();

    let objectUrl: string | null = null;
    let disposed = false;

    async function loadAvatar() {
      try {
        const response = await fetch(
          `${API_BASE}${endpoint}`,
          {
            method: "GET",
            headers: {
              Authorization: `Bearer ${token}`,
            },
            cache: "no-store",
            redirect: "error",
            credentials: "omit",
            signal: controller.signal,
          },
        );

        if (!response.ok) return;

        const mediaType = (
          response.headers.get("content-type") ?? ""
        ).split(";")[0].trim().toLowerCase();

        if (!ALLOWED_IMAGE_TYPES.has(mediaType)) return;

        const reader = response.body?.getReader();

        if (!reader) return;

        const chunks: BlobPart[] = [];
        let total = 0;

        try {
          while (true) {
            const { done, value } = await reader.read();

            if (done) break;

            total += value.byteLength;

            if (total > MAX_AVATAR_BYTES) {
              await reader.cancel();
              return;
            }

            chunks.push(new Uint8Array(value).buffer);
          }
        } finally {
          reader.releaseLock();
        }

        if (disposed || total === 0) return;

        const blob = new Blob(chunks, {
          type: mediaType,
        });

        objectUrl = URL.createObjectURL(blob);

        setResult({
          requestKey,
          token: token!,
          url: objectUrl,
        });
      } catch {
        // Unavailable private media uses the existing avatar fallback.
      } finally {
        controller.abort();
      }
    }

    void loadAvatar();

    return () => {
      disposed = true;
      controller.abort();

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [avatarReference, endpoint, requestKey, token]);

  if (
    !token ||
    !avatarReference ||
    !result ||
    result.requestKey !== requestKey ||
    result.token !== token
  ) {
    return null;
  }

  return result.url;
}
