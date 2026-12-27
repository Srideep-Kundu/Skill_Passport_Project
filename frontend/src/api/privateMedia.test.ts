import { describe, expect, it } from "vitest";
import { classifyLectureMedia } from "./privateMedia";

describe("classifyLectureMedia", () => {
  it.each([
    [
      "/learning/faculty-videos/12345678-1234-1234-1234-123456789abc/media",
      "private",
    ],
    [
      "/uploads/videos/historical.mp4",
      "legacy",
    ],
    [
      "https://www.youtube.com/watch?v=abcdefghijk",
      "external",
    ],
    [
      "https://example.test/lecture.mp4",
      "external",
    ],
    [
      "https://example.test/uploads/videos/private.mp4",
      "unsupported",
    ],
    [
      "/learning/faculty-videos/invalid/media",
      "unsupported",
    ],
    [
      "/uploads/resumes/document.pdf",
      "unsupported",
    ],
    [
      "//example.test/video.mp4",
      "unsupported",
    ],
    [
      "",
      "unsupported",
    ],
    [
      "https://user:password@example.test/video.mp4",
      "unsupported",
    ],
  ])("classifies %s as %s", (reference, expected) => {
    expect(classifyLectureMedia(reference)).toBe(expected);
  });
});
