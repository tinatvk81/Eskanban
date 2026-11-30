import { beforeEach, describe, expect, it, vi } from "vitest";

const apiFetch = vi.fn();
vi.mock("@/lib/api", () => ({
  apiFetch: (...args: unknown[]) => apiFetch(...args),
}));

const getSessionToken = vi.fn();
vi.mock("@/lib/session", () => ({
  getSessionToken: () => getSessionToken(),
}));

import { POST } from "./route";

const sameOrigin = { "sec-fetch-site": "same-origin" };
const validBody = { full_name: "علی رضایی", phone: "09121112233", role: "advisor", password: "Temp1234abcd" };

function createRequest(body?: unknown, headers: Record<string, string> = sameOrigin) {
  return new Request("http://app.test/api/users", {
    method: "POST",
    headers: {
      host: "app.test",
      ...(body !== undefined ? { "content-type": "application/json" } : {}),
      ...headers,
    },
    ...(body !== undefined ? { body: typeof body === "string" ? body : JSON.stringify(body) } : {}),
  });
}

describe("POST /api/users", () => {
  beforeEach(() => {
    apiFetch.mockReset();
    getSessionToken.mockReset();
  });

  it("refuses cross-site requests without touching session or backend", async () => {
    const res = await POST(createRequest(validBody, { "sec-fetch-site": "cross-site" }));
    expect(res.status).toBe(403);
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("rejects malformed JSON before authentication", async () => {
    const res = await POST(createRequest("{invalid-json"));
    expect(res.status).toBe(400);
    expect((await res.json()).error.code).toBe("invalid_input");
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("rejects an invalid body with 422 before authentication", async () => {
    const res = await POST(createRequest({ full_name: "", phone: "" }));
    expect(res.status).toBe(422);
    expect((await res.json()).error.code).toBe("invalid_input");
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("requires a signed-in session", async () => {
    getSessionToken.mockResolvedValue(null);
    const res = await POST(createRequest(validBody));
    expect(res.status).toBe(401);
    expect((await res.json()).error.code).toBe("not_authenticated");
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("forwards a clean payload to the backend and passes the response through", async () => {
    getSessionToken.mockResolvedValue("tok");
    apiFetch.mockResolvedValue({ ok: true, status: 201, data: { id: "u1" } });
    const res = await POST(createRequest({ ...validBody, email: " a@b.co ", extra: "nope" }));
    expect(res.status).toBe(201);
    expect(await res.json()).toEqual({ id: "u1" });
    expect(apiFetch).toHaveBeenCalledWith("/api/v1/users", expect.objectContaining({
      method: "POST",
      token: "tok",
      body: { full_name: "علی رضایی", phone: "09121112233", role: "advisor", password: "Temp1234abcd", email: "a@b.co" },
    }));
  });

  it("passes backend errors through unchanged", async () => {
    getSessionToken.mockResolvedValue("tok");
    apiFetch.mockResolvedValue({ ok: false, status: 409, error: { code: "seat_limit_reached", message: "full" } });
    const res = await POST(createRequest(validBody));
    expect(res.status).toBe(409);
    expect((await res.json()).error.code).toBe("seat_limit_reached");
  });
});
