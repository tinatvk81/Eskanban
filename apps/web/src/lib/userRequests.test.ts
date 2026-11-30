import { describe, expect, it } from "vitest";
import { buildCreateUserBody, buildUserActionRequest } from "./userRequests";

const UUID = "3f2b8c1e-5d4a-4b7e-9c1a-2f6d8e0a1b3c";

describe("buildCreateUserBody", () => {
  it("builds the minimal advisor payload with trimmed values", () => {
    const r = buildCreateUserBody({ full_name: "  علی  ", phone: " 0912 ", role: "advisor", password: "secret12" });
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect(r.path).toBe("/api/v1/users");
    expect(r.body).toEqual({ full_name: "علی", phone: "0912", role: "advisor", password: "secret12" });
  });

  it("keeps an optional email and drops unknown fields", () => {
    const r = buildCreateUserBody({ full_name: "x", phone: "y", role: "advisor", password: "p", email: " a@b.co ", extra: "nope" });
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect(r.body).toEqual({ full_name: "x", phone: "y", role: "advisor", password: "p", email: "a@b.co" });
  });

  it("defaults the role to advisor", () => {
    const r = buildCreateUserBody({ full_name: "x", phone: "y", password: "p" });
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect((r.body as Record<string, unknown>).role).toBe("advisor");
  });

  it("rejects missing or oversized fields with 422", () => {
    expect(buildCreateUserBody({ phone: "1", password: "p" })).toMatchObject({ ok: false, status: 422, code: "invalid_input" });
    expect(buildCreateUserBody({ full_name: "n", password: "p" })).toMatchObject({ ok: false, status: 422 });
    expect(buildCreateUserBody({ full_name: "n", phone: "1" })).toMatchObject({ ok: false, status: 422 });
    expect(buildCreateUserBody({ full_name: "a".repeat(121), phone: "1", password: "p" })).toMatchObject({ ok: false, status: 422 });
    expect(buildCreateUserBody({ full_name: "n", phone: "1", password: "p", role: "admin" })).toMatchObject({ ok: false, status: 422 });
    expect(buildCreateUserBody({ full_name: "n", phone: "1", password: "a".repeat(129) })).toMatchObject({ ok: false, status: 422 });
    expect(buildCreateUserBody({ full_name: "n", phone: "1", password: "p", email: "a".repeat(255) })).toMatchObject({ ok: false, status: 422 });
  });

  it("handles non-object input", () => {
    expect(buildCreateUserBody(null)).toMatchObject({ ok: false, status: 422 });
    expect(buildCreateUserBody("x")).toMatchObject({ ok: false, status: 422 });
  });
});

describe("buildUserActionRequest", () => {
  it("maps activate/deactivate to the right paths without a body", () => {
    expect(buildUserActionRequest(UUID, "activate", null)).toEqual({ ok: true, path: `/api/v1/users/${UUID}/activate` });
    expect(buildUserActionRequest(UUID, "deactivate", undefined)).toEqual({ ok: true, path: `/api/v1/users/${UUID}/deactivate` });
  });

  it("forwards reset-password with only new_password", () => {
    const r = buildUserActionRequest(UUID, "reset-password", { new_password: "temp1234", hacker: "x" });
    expect(r).toEqual({ ok: true, path: `/api/v1/users/${UUID}/reset-password`, body: { new_password: "temp1234" } });
  });

  it("returns 404 user_not_found for a non-uuid id", () => {
    expect(buildUserActionRequest("../etc/passwd", "activate", null)).toMatchObject({ ok: false, status: 404, code: "user_not_found" });
  });

  it("returns 404 not_found for an unknown action", () => {
    expect(buildUserActionRequest(UUID, "delete", null)).toMatchObject({ ok: false, status: 404, code: "not_found" });
  });

  it("validates new_password for reset", () => {
    expect(buildUserActionRequest(UUID, "reset-password", {})).toMatchObject({ ok: false, status: 422 });
    expect(buildUserActionRequest(UUID, "reset-password", { new_password: "a".repeat(129) })).toMatchObject({ ok: false, status: 422 });
  });
});
