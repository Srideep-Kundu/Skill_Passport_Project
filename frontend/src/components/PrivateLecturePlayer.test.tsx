import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PrivateLecturePlayer } from "./PrivateLecturePlayer";

describe("PrivateLecturePlayer", () => {
  it.each([
    [
      "/uploads/videos/historical.mp4",
      "This lecture is awaiting private storage migration.",
    ],
    [
      "/learning/faculty-videos/12345678-1234-1234-1234-123456789abc/media",
      "Secure lecture playback is currently unavailable.",
    ],
    [
      "/uploads/resumes/document.pdf",
      "This media reference is unsupported.",
    ],
  ])("handles protected media without public fallback", (reference, message) => {
    const { container } = render(
      <PrivateLecturePlayer reference={reference} />,
    );

    expect(screen.getByRole("status")).toHaveTextContent(message);

    expect(container.querySelector("iframe")).toBeNull();
    expect(container.querySelector("video")).toBeNull();
    expect(container.querySelector("a")).toBeNull();
  });
});
