import { beforeEach, describe, expect, it, vi } from "vitest";

const apiFetch = vi.fn();
vi.mock("@/lib/api", () => ({ apiFetch: (...args: unknown[]) => apiFetch(...args) }));

const getSessionToken = vi.fn();
vi.mock("@/lib/session", () => ({ getSessionToken: () => getSessionToken() }));

import { POST } from "./route";

const LISTING_ID = "123e4567-e89b-42d3-a456-426614174000";
const USER_ID = "223e4567-e89b-42d3-a456-426614174000";
const sameOrigin = { "sec-fetch-site": "same-origin" };

function request(action: string, body?: unknown) {
  return new Request(`http://app.test/api/listings/${LISTING_ID}/${action}`, {
    method: "POST",
    headers: {
      host: "app.test",
      ...sameOrigin,
      ...(body !== undefined ? { "content-type": "application/json" } : {}),
    },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  });
}

function params(action: string) {
  return { params: Promise.resolve({ id: LISTING_ID, action }) };
}

describe("POST /api/listings/[id]/[action]", () => {
  beforeEach(() => {
    apiFetch.mockReset();
    getSessionToken.mockReset();
  });

  it("requires a rejection reason before authentication", async () => {
    const response = await POST(request("dismiss"), params("dismiss"));
    expect(response.status).toBe(422);
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("forwards a normalized rejection reason", async () => {
    getSessionToken.mockResolvedValue("session-token");
    apiFetch.mockResolvedValue({ ok: true, status: 200, data: { status: "dismissed" } });
    const response = await POST(
      request("dismiss", { reason: "  unsuitable  " }),
      params("dismiss"),
    );
    expect(response.status).toBe(200);
    expect(apiFetch).toHaveBeenCalledWith(
      `/api/v1/listings/${LISTING_ID}/dismiss`,
      { method: "POST", token: "session-token", body: { reason: "unsuitable" } },
    );
  });

  it("forwards personal pin actions without a request body", async () => {
    getSessionToken.mockResolvedValue("session-token");
    apiFetch.mockResolvedValue({ ok: true, status: 200, data: { is_pinned: true } });
    const response = await POST(request("pin"), params("pin"));
    expect(response.status).toBe(200);
    expect(apiFetch).toHaveBeenCalledWith(
      `/api/v1/listings/${LISTING_ID}/pin`,
      { method: "POST", token: "session-token", body: undefined },
    );
  });

  it("forwards a validated assignment target", async () => {
    getSessionToken.mockResolvedValue("session-token");
    apiFetch.mockResolvedValue({ ok: true, status: 200, data: { assigned_user_id: USER_ID } });
    const response = await POST(
      request("assign", { assigned_user_id: USER_ID, unexpected: "ignored" }),
      params("assign"),
    );
    expect(response.status).toBe(200);
    expect(apiFetch).toHaveBeenCalledWith(
      `/api/v1/listings/${LISTING_ID}/assign`,
      { method: "POST", token: "session-token", body: { assigned_user_id: USER_ID } },
    );
  });
});
