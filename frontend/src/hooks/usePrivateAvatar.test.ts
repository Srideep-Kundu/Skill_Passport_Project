import { renderHook, waitFor, cleanup } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { usePrivateAvatar } from "./usePrivateAvatar";

const avatar = "/uploads/avatars/test.png";
const token = "synthetic-test-token";

function imageResponse() {
  return new Response(
    new Uint8Array([1, 2, 3, 4]),
    {
      status: 200,
      headers: {
        "Content-Type": "image/png",
      },
    },
  );
}

describe("usePrivateAvatar", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async () => imageResponse()),
    );

    vi.stubGlobal("URL", class extends URL {
      static createObjectURL = vi.fn(
        () => "blob:authorized-avatar"
      );

      static revokeObjectURL = vi.fn();
    });
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("fetches an owner avatar through the protected endpoint", async () => {
    const { result } = renderHook(
      () => usePrivateAvatar(avatar, token)
    );

    await waitFor(() => {
      expect(result.current).toBe("blob:authorized-avatar");
    });

    expect(fetch).toHaveBeenCalledWith(
      expect.stringMatching(/\/auth\/me\/avatar$/),
      expect.objectContaining({
        headers: {
          Authorization: `Bearer ${token}`,
        },
        cache: "no-store",
        redirect: "error",
        credentials: "omit",
      }),
    );
  });

  it("uses the privacy-aware endpoint for another account", async () => {
    const { result } = renderHook(
      () => usePrivateAvatar(
        avatar,
        token,
        "student-fixture",
      )
    );

    await waitFor(() => {
      expect(result.current).toBe("blob:authorized-avatar");
    });

    expect(fetch).toHaveBeenCalledWith(
      expect.stringMatching(
        /\/auth\/profiles\/student-fixture\/avatar$/
      ),
      expect.anything(),
    );
  });

  it("does not request media without authentication", () => {
    const { result } = renderHook(
      () => usePrivateAvatar(avatar, null)
    );

    expect(result.current).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("does not fetch an arbitrary external URL", () => {
    const { result } = renderHook(
      () => usePrivateAvatar(
        "https://example.test/avatar.png",
        token,
      )
    );

    expect(result.current).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("does not create an object URL for denied media", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(null, { status: 404 })
    );

    const { result } = renderHook(
      () => usePrivateAvatar(avatar, token)
    );

    await waitFor(() => {
      expect(fetch).toHaveBeenCalledOnce();
    });

    expect(result.current).toBeNull();
    expect(URL.createObjectURL).not.toHaveBeenCalled();
  });

  it("revokes the authorized object URL on unmount", async () => {
    const { result, unmount } = renderHook(
      () => usePrivateAvatar(avatar, token)
    );

    await waitFor(() => {
      expect(result.current).toBe("blob:authorized-avatar");
    });

    unmount();

    expect(URL.revokeObjectURL).toHaveBeenCalledWith(
      "blob:authorized-avatar"
    );
  });

  it("removes the displayed avatar when authentication ends", async () => {
    const { result, rerender } = renderHook(
      ({ accessToken }: { accessToken: string | null }) =>
        usePrivateAvatar(avatar, accessToken),
      {
        initialProps: { accessToken: token } as {
          accessToken: string | null;
        },
      },
    );

    await waitFor(() => {
      expect(result.current).toBe("blob:authorized-avatar");
    });

    rerender({ accessToken: null });

    expect(result.current).toBeNull();

    expect(URL.revokeObjectURL).toHaveBeenCalledWith(
      "blob:authorized-avatar"
    );
  });
});
