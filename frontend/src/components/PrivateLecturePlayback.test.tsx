import {
  cleanup,
  render,
  screen,
  waitFor,
} from "@testing-library/react";

import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { PrivateLecturePlayer } from "./PrivateLecturePlayer";

const reference =
  "/learning/faculty-videos/12345678-1234-1234-1234-123456789abc/media";

const token = "synthetic-playback-token";

function videoResponse() {
  return new Response(
    new Uint8Array([1, 2, 3, 4]),
    {
      status: 200,
      headers: {
        "Content-Type": "video/mp4",
        "Content-Length": "4",
      },
    },
  );
}

describe("Authenticated private lecture playback", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async () => videoResponse()),
    );

    vi.stubGlobal("URL", class extends URL {
      static createObjectURL = vi.fn(
        () => "blob:private-video-fixture"
      );

      static revokeObjectURL = vi.fn();
    });
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("renders authorized media using a temporary object URL", async () => {
    render(
      <PrivateLecturePlayer
        reference={reference}
        token={token}
      />,
    );

    await waitFor(() => {
      expect(
        screen.getByLabelText("Private lecture video")
      ).toHaveAttribute("src", "blob:private-video-fixture");
    });

    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining(reference),
      expect.objectContaining({
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "video/mp4, video/webm",
        },
        cache: "no-store",
        credentials: "omit",
        redirect: "error",
      }),
    );
  });

  it.each([401, 403, 404])(
    "does not render denied media with status %s",
    async (status) => {
      vi.mocked(fetch).mockResolvedValueOnce(
        new Response(null, { status }),
      );

      const { container } = render(
        <PrivateLecturePlayer
          reference={reference}
          token={token}
        />,
      );

      await waitFor(() => {
        expect(screen.getByRole("status"))
          .toHaveTextContent("This lecture is unavailable.");
      });

      expect(container.querySelector("video")).toBeNull();
      expect(URL.createObjectURL).not.toHaveBeenCalled();
    },
  );

  it("rejects an unsupported response content type", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response("synthetic text", {
        status: 200,
        headers: {
          "Content-Type": "text/plain",
        },
      }),
    );

    render(
      <PrivateLecturePlayer
        reference={reference}
        token={token}
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole("status"))
        .toHaveTextContent("Unsupported lecture media.");
    });

    expect(URL.createObjectURL).not.toHaveBeenCalled();
  });

  it("rejects an oversized declared response", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(null, {
        status: 200,
        headers: {
          "Content-Type": "video/mp4",
          "Content-Length": String(200 * 1024 * 1024 + 1),
        },
      }),
    );

    render(
      <PrivateLecturePlayer
        reference={reference}
        token={token}
      />,
    );

    await waitFor(() => {
      expect(screen.getByRole("status"))
        .toHaveTextContent("Lecture exceeds the playback size limit.");
    });

    expect(URL.createObjectURL).not.toHaveBeenCalled();
  });

  it("does not send authentication to external media", () => {
    render(
      <PrivateLecturePlayer
        reference="https://example.test/video.mp4"
        token={token}
      />,
    );

    expect(fetch).not.toHaveBeenCalled();
  });

  it("revokes the object URL on unmount", async () => {
    const { unmount } = render(
      <PrivateLecturePlayer
        reference={reference}
        token={token}
      />,
    );

    await screen.findByLabelText("Private lecture video");

    unmount();

    expect(URL.revokeObjectURL).toHaveBeenCalledWith(
      "blob:private-video-fixture",
    );
  });

  it("removes private media when authentication ends", async () => {
    const { rerender } = render(
      <PrivateLecturePlayer
        reference={reference}
        token={token}
      />,
    );

    await screen.findByLabelText("Private lecture video");

    rerender(
      <PrivateLecturePlayer
        reference={reference}
        token={null}
      />,
    );

    expect(
      screen.queryByLabelText("Private lecture video"),
    ).not.toBeInTheDocument();

    expect(URL.revokeObjectURL).toHaveBeenCalledWith(
      "blob:private-video-fixture",
    );
  });
});
