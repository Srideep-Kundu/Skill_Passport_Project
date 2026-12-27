import { useEffect, useState } from "react";
import { classifyLectureMedia } from "../api/privateMedia";
import { apiUrl } from "../api/client";

const MAX_VIDEO_BYTES = 200 * 1024 * 1024;

const ALLOWED_VIDEO_TYPES = new Set([
  "video/mp4",
  "video/webm",
]);

interface PrivateLecturePlayerProps {
  reference: string;
  token?: string | null;
}

interface PlaybackResult {
  reference: string;
  token: string;
  url: string;
}

interface PlaybackFailure {
  reference: string;
  token: string;
  message: string;
}

export function PrivateLecturePlayer({
  reference,
  token,
}: PrivateLecturePlayerProps) {
  const kind = classifyLectureMedia(reference);

  const [result, setResult] =
    useState<PlaybackResult | null>(null);

  const [failure, setFailure] =
    useState<PlaybackFailure | null>(null);

  useEffect(() => {
    if (kind !== "private" || !token) return;

    const controller = new AbortController();

    let disposed = false;
    let objectUrl: string | null = null;

    const accessToken = token;

    function fail(message: string) {
      if (!disposed) {
        setFailure({
          reference,
          token: accessToken,
          message,
        });
      }
    }

    async function loadVideo() {
      try {
        const response = await fetch(
          `${apiUrl}${reference}`,
          {
            method: "GET",
            headers: {
              Authorization: `Bearer ${accessToken}`,
              Accept: "video/mp4, video/webm",
            },
            cache: "no-store",
            credentials: "omit",
            redirect: "error",
            signal: controller.signal,
          },
        );

        if (response.status !== 200) {
          fail("This lecture is unavailable.");
          return;
        }

        const contentType = (
          response.headers.get("content-type") ?? ""
        ).split(";")[0].trim().toLowerCase();

        if (!ALLOWED_VIDEO_TYPES.has(contentType)) {
          fail("Unsupported lecture media.");
          return;
        }

        const lengthHeader =
          response.headers.get("content-length");

        if (lengthHeader !== null) {
          const length = Number(lengthHeader);

          if (
            !Number.isSafeInteger(length) ||
            length <= 0 ||
            length > MAX_VIDEO_BYTES
          ) {
            fail("Lecture exceeds the playback size limit.");
            return;
          }
        }

        const reader = response.body?.getReader();

        if (!reader) {
          fail("Unable to load lecture media.");
          return;
        }

        const chunks: BlobPart[] = [];
        let total = 0;

        try {
          while (true) {
            const { done, value } = await reader.read();

            if (done) break;

            total += value.byteLength;

            if (total > MAX_VIDEO_BYTES) {
              await reader.cancel();
              fail("Lecture exceeds the playback size limit.");
              return;
            }

            chunks.push(new Uint8Array(value).buffer);
          }
        } finally {
          reader.releaseLock();
        }

        if (disposed) return;

        if (total === 0) {
          fail("Lecture media is empty.");
          return;
        }

        objectUrl = URL.createObjectURL(
          new Blob(chunks, {
            type: contentType,
          }),
        );

        setResult({
          reference,
          token: accessToken,
          url: objectUrl,
        });

        setFailure(null);
      } catch {
        if (!controller.signal.aborted) {
          fail("Unable to load private lecture media.");
        }
      } finally {
        controller.abort();
      }
    }

    void loadVideo();

    return () => {
      disposed = true;
      controller.abort();

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [reference, token, kind]);

  const validResult =
    kind === "private" &&
    token &&
    result?.reference === reference &&
    result.token === token;

  if (validResult) {
    return (
      <video
        src={result.url}
        controls
        playsInline
        preload="metadata"
        aria-label="Private lecture video"
        className="h-full w-full"
      />
    );
  }

  let message: string;

  if (kind === "legacy") {
    message =
      "This lecture is awaiting private storage migration.";
  } else if (kind !== "private") {
    message = "This media reference is unsupported.";
  } else if (!token) {
    message =
      "Secure lecture playback is currently unavailable.";
  } else if (
    failure?.reference === reference &&
    failure.token === token
  ) {
    message = failure.message;
  } else {
    message = "Loading private lecture...";
  }

  return (
    <div
      role="status"
      className="flex h-full w-full items-center justify-center p-6 text-center text-sm text-white"
    >
      {message}
    </div>
  );
}
