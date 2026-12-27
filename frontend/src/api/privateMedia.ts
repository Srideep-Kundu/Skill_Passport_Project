export type LectureMediaKind =
  | "private"
  | "legacy"
  | "external"
  | "unsupported";

const PRIVATE_LECTURE_PATTERN =
  /^\/learning\/faculty-videos\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\/media$/i;

export function classifyLectureMedia(
  reference: string,
): LectureMediaKind {
  if (PRIVATE_LECTURE_PATTERN.test(reference)) {
    return "private";
  }

  if (reference.startsWith("/uploads/videos/")) {
    return "legacy";
  }

  try {
    const url = new URL(reference);

    if (
      (url.protocol === "https:" ||
        url.protocol === "http:") &&
      !url.username &&
      !url.password
    ) {
      if (
        url.pathname.startsWith("/uploads/") ||
        url.pathname.startsWith("/learning/faculty-videos/")
      ) {
        return "unsupported";
      }

      return "external";
    }
  } catch {
    return "unsupported";
  }

  return "unsupported";
}
