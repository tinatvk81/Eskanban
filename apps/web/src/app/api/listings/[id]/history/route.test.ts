import { beforeEach, describe, expect, it, vi } from "vitest";

const apiFetch = vi.fn();
vi.mock("@/lib/api", () => ({ apiFetch: (...args: unknown[]) => apiFetch(...args) }));

const getSessionToken = vi.fn();
vi.mock("@/lib/session", () => ({ getSessionToken: () => getSessionToken() }));

import { GET } from "./route";

const LISTING_ID = "123e4567-e89b-42d3-a456-426614174000";

function params(id = LISTING_ID) {
  return { params: Promise.resolve({ id }) };
}

describe("GET /api/listings/[id]/history", () => {
  beforeEach(() => {
    apiFetch.mockReset();
    getSessionToken.mockReset();
  });

  it("rejects malformed IDs before authentication", async () => {
    const response = await GET(new Request("http://app.test"), params("not-a-uuid"));
    expect(response.status).toBe(400);
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("requires a session and forwards the history request without caching", async () => {
    getSessionToken.mockResolvedValue("session-token");
    apiFetch.mockResolvedValue({ ok: true, status: 200, data: [] });
    const response = await GET(new Request("http://app.test"), params());
    expect(response.status).toBe(200);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(await response.json()).toEqual([]);
    expect(apiFetch).toHaveBeenCalledWith(
      `/api/v1/listings/${LISTING_ID}/history`,
      { token: "session-token" },
    );
  });
});
