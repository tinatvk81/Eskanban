import { isUuid } from "./propertyDetail";

export type UserRequest =
  | { ok: true; path: string; body?: unknown }
  | { ok: false; status: number; code: string; message: string };

const ROLES = ["advisor", "manager"];
const ACTIONS = ["activate", "deactivate", "reset-password"];

const fail = (status: number, code: string, message: string): UserRequest => ({
  ok: false,
  status,
  code,
  message,
});
const invalid = (message: string) => fail(422, "invalid_input", message);
const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);

const cleanText = (v: unknown): string => (typeof v === "string" ? v.trim() : "");

/**
 * Turns a browser request into the exact backend call. Only known fields are
 * forwarded and the backend stays the real authority on roles, seats and
 * password rules.
 */
export function buildCreateUserBody(raw: unknown): UserRequest {
  const body = isRecord(raw) ? raw : {};
  const full_name = cleanText(body.full_name);
  const phone = cleanText(body.phone);
  const role = typeof body.role === "string" ? body.role : "advisor";
  const email = cleanText(body.email);
  const password = typeof body.password === "string" ? body.password : "";

  if (!full_name || full_name.length > 120) return invalid("invalid full_name");
  if (!phone || phone.length > 32) return invalid("invalid phone");
  if (!ROLES.includes(role)) return invalid("invalid role");
  if (!password || password.length > 128) return invalid("invalid password");

  const payload: Record<string, unknown> = { full_name, phone, role, password };
  if (email) {
    if (email.length > 254) return invalid("invalid email");
    payload.email = email;
  }
  return { ok: true, path: "/api/v1/users", body: payload };
}

export function buildUserActionRequest(id: string, action: string, raw: unknown): UserRequest {
  if (!isUuid(id)) return fail(404, "user_not_found", "user not found");
  if (!ACTIONS.includes(action)) return fail(404, "not_found", "unknown action");
  const base = `/api/v1/users/${id}`;

  if (action === "reset-password") {
    const password = isRecord(raw) && typeof raw.new_password === "string" ? raw.new_password : "";
    if (!password || password.length > 128) return invalid("invalid new_password");
    return { ok: true, path: `${base}/reset-password`, body: { new_password: password } };
  }
  return { ok: true, path: `${base}/${action}` };
}