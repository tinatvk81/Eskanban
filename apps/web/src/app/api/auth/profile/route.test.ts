import { beforeEach, describe, expect, it, vi } from "vitest";

const apiFetch = vi.fn();
vi.mock("@/lib/api", () => ({
  apiFetch: (...args: unknown[]) => apiFetch(...args),
}));

const getSessionToken = vi.fn();
vi.mock("@/lib/session", () => ({
  getSessionToken: () => getSessionToken(),
}));

import { PUT } from "./route";

const sameOrigin = { "sec-fetch-site": "same-origin" };
const validBody = { full_name: "علی رضایی", email: "ali@example.com" };

function createRequest(body?: unknown, headers: Record<string, string> = sameOrigin) {
  return new Request("http://app.test/api/auth/profile", {
    method: "PUT",
    headers: {
      host: "app.test",
      ...(body !== undefined ? { "content-type": "application/json" } : {}),
      ...headers,
    },
    ...(body !== undefined ? { body: typeof body === "string" ? body : JSON.stringify(body) } : {}),
  });
}

describe("PUT /api/auth/profile", () => {
  beforeEach(() => {
    apiFetch.mockReset();
    getSessionToken.mockReset();
  });

  it("refuses cross-site requests without touching session or backend", async () => {
    const res = await PUT(createRequest(validBody, { "sec-fetch-site": "cross-site" }));
    expect(res.status).toBe(403);
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("rejects malformed JSON before authentication", async () => {
    const res = await PUT(createRequest("{invalid-json"));
    expect(res.status).toBe(400);
    expect((await res.json()).error.code).toBe("invalid_input");
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("rejects an invalid body with 422 before authentication", async () => {
    const res = await PUT(createRequest({ full_name: "" }));
    expect(res.status).toBe(422);
    expect((await res.json()).error.code).toBe("invalid_input");
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("requires a signed-in session", async () => {
    getSessionToken.mockResolvedValue(null);
    const res = await PUT(createRequest(validBody));
    expect(res.status).toBe(401);
    expect((await res.json()).error.code).toBe("not_authenticated");
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("forwards a clean payload to the backend, dropping an attempted phone change", async () => {
    getSessionToken.mockResolvedValue("tok");
    apiFetch.mockResolvedValue({ ok: true, status: 200, data: { id: "u1" } });
    const res = await PUT(createRequest({ ...validBody, phone: "09120000000" }));
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ id: "u1" });
    expect(apiFetch).toHaveBeenCalledWith(
      "/api/v1/auth/me",
      expect.objectContaining({
        method: "PUT",
        token: "tok",
        body: { full_name: "علی رضایی", email: "ali@example.com" },
      }),
    );
  });

  it("clears the email by sending null when the field is blank", async () => {
    getSessionToken.mockResolvedValue("tok");
    apiFetch.mockResolvedValue({ ok: true, status: 200, data: { id: "u1" } });
    await PUT(createRequest({ full_name: "Name", email: "  " }));
    expect(apiFetch).toHaveBeenCalledWith(
      "/api/v1/auth/me",
      expect.objectContaining({ body: { full_name: "Name", email: null } }),
    );
  });

  it("passes backend errors through unchanged", async () => {
    getSessionToken.mockResolvedValue("tok");
    apiFetch.mockResolvedValue({
      ok: false,
      status: 409,
      error: { code: "email_taken", message: "taken" },
    });
    const res = await PUT(createRequest(validBody));
    expect(res.status).toBe(409);
    expect((await res.json()).error.code).toBe("email_taken");
  });
});
