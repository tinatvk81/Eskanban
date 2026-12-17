import { describe, expect, it } from "vitest";
import { buildUpdateProfileBody } from "./accountRequests";

describe("buildUpdateProfileBody", () => {
  it("builds the payload with trimmed values", () => {
    const r = buildUpdateProfileBody({ full_name: "  علی رضایی  ", email: " a@b.co " });
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect(r.path).toBe("/api/v1/auth/me");
    expect(r.body).toEqual({ full_name: "علی رضایی", email: "a@b.co" });
  });

  it("sends null to clear a blank or missing email", () => {
    const blank = buildUpdateProfileBody({ full_name: "Name", email: "   " });
    expect(blank.ok && blank.body).toEqual({ full_name: "Name", email: null });
    const missing = buildUpdateProfileBody({ full_name: "Name" });
    expect(missing.ok && missing.body).toEqual({ full_name: "Name", email: null });
  });

  it("drops unknown fields, including an attempt to change the phone", () => {
    const r = buildUpdateProfileBody({ full_name: "Name", email: "a@b.co", phone: "09120000000" });
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect(r.body).toEqual({ full_name: "Name", email: "a@b.co" });
  });

  it("rejects a missing or oversized full name with 422", () => {
    expect(buildUpdateProfileBody({ email: "a@b.co" })).toMatchObject({
      ok: false,
      status: 422,
      code: "invalid_input",
    });
    expect(buildUpdateProfileBody({ full_name: "   " })).toMatchObject({ ok: false, status: 422 });
    expect(buildUpdateProfileBody({ full_name: "a".repeat(121) })).toMatchObject({
      ok: false,
      status: 422,
    });
  });

  it("rejects an oversized email with 422", () => {
    expect(buildUpdateProfileBody({ full_name: "Name", email: "a".repeat(255) })).toMatchObject({
      ok: false,
      status: 422,
    });
  });

  it("handles non-object input", () => {
    expect(buildUpdateProfileBody(null)).toMatchObject({ ok: false, status: 422 });
    expect(buildUpdateProfileBody("x")).toMatchObject({ ok: false, status: 422 });
  });
});
