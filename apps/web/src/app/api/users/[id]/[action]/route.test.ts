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

const UUID = "3f2b8c1e-5d4a-4b7e-9c1a-2f6d8e0a1b3c";
const sameOrigin = { "sec-fetch-site": "same-origin" };

function createRequest(id: string, action: string, body?: unknown, headers: Record<string, string> = sameOrigin) {
  return new Request(`http://app.test/api/users/${id}/${action}`, {
    method: "POST",
    headers: {
      host: "app.test",
      ...(body !== undefined ? { "content-type": "application/json" } : {}),
      ...headers,
    },
    ...(body !== undefined ? { body: typeof body === "string" ? body : JSON.stringify(body) } : {}),
  });
}

function run(id: string, action: string, body?: unknown, headers?: Record<string, string>) {
  return POST(createRequest(id, action, body, headers), {
    params: Promise.resolve({ id, action }),
  });
}

describe("POST /api/users/[id]/[action]", () => {
  beforeEach(() => {
    apiFetch.mockReset();
    getSessionToken.mockReset();
  });

  it("refuses cross-site requests without touching session or backend", async () => {
    const res = await run(UUID, "activate", undefined, { "sec-fetch-site": "cross-site" });
    expect(res.status).toBe(403);
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("refuses requests with no origin information", async () => {
    const res = await run(UUID, "activate", undefined, {});
    expect(res.status).toBe(403);
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("rejects malformed JSON before authentication", async () => {
    const res = await run(UUID, "deactivate", "{invalid-json");
    expect(res.status).toBe(400);
    expect((await res.json()).error.code).toBe("invalid_input");
    expect(getSessionToken).not.toHaveBeenCalled();
  });

  it("returns 404 user_not_found for a non-uuid id before auth", async () => {
    const res = await run("not-a-uuid", "activate");
    expect(res.status).toBe(404);
    expect((await res.json()).error.code).toBe("user_not_found");
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("returns 404 for an unknown action before auth", async () => {
    const res = await run(UUID, "delete");
    expect(res.status).toBe(404);
    expect((await res.json()).error.code).toBe("not_found");
  });

  it("requires a signed-in session", async () => {
    getSessionToken.mockResolvedValue(null);
    const res = await run(UUID, "activate");
    expect(res.status).toBe(401);
    expect((await res.json()).error.code).toBe("not_authenticated");
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("validates new_password for reset-password before auth", async () => {
    const res = await run(UUID, "reset-password", {});
    expect(res.status).toBe(422);
    expect(getSessionToken).not.toHaveBeenCalled();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("forwards activate to the backend and passes the response through", async () => {
    getSessionToken.mockResolvedValue("tok");
    apiFetch.mockResolvedValue({ ok: true, status: 200, data: { id: UUID, is_active: true } });
    const res = await run(UUID, "activate");
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ id: UUID, is_active: true });
    expect(apiFetch).toHaveBeenCalledWith(`/api/v1/users/${UUID}/activate`, expect.objectContaining({
      method: "POST", token: "tok",
    }));
  });

  it("forwards reset-password with only new_password", async () => {
    getSessionToken.mockResolvedValue("tok");
    apiFetch.mockResolvedValue({ ok: true, status: 200, data: { ok: true } });
    const res = await run(UUID, "reset-password", { new_password: "Temp1234abcd", extra: "x" });
    expect(res.status).toBe(200);
    expect(apiFetch).toHaveBeenCalledWith(`/api/v1/users/${UUID}/reset-password`, expect.objectContaining({
      method: "POST", token: "tok", body: { new_password: "Temp1234abcd" },
    }));
  });

  it("passes backend errors through unchanged", async () => {
    getSessionToken.mockResolvedValue("tok");
    apiFetch.mockResolvedValue({ ok: false, status: 404, error: { code: "user_not_found", message: "gone" } });
    const res = await run(UUID, "deactivate");
    expect(res.status).toBe(404);
    expect((await res.json()).error.code).toBe("user_not_found");
  });
});
