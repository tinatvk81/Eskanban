export type AccountRequest =
  | { ok: true; path: string; body?: unknown }
  | { ok: false; status: number; code: string; message: string };

const fail = (status: number, code: string, message: string): AccountRequest => ({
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
 * Turns a browser request into the exact backend call for a self-service profile
 * edit. Only full_name and email are forwarded; the phone number (login id) is
 * never accepted here. An empty email clears it (sent as null).
 */
export function buildUpdateProfileBody(raw: unknown): AccountRequest {
  const body = isRecord(raw) ? raw : {};
  const full_name = cleanText(body.full_name);
  const email = cleanText(body.email);

  if (!full_name || full_name.length > 120) return invalid("invalid full_name");
  if (email.length > 254) return invalid("invalid email");

  return { ok: true, path: "/api/v1/auth/me", body: { full_name, email: email || null } };
}

export function buildUpdatePreferencesBody(raw: unknown): AccountRequest {
  const body = isRecord(raw) ? raw : {};
  const theme = body.theme_override;
  const currency = body.currency_override;
  const themeOk = theme === null || theme === "light" || theme === "dark";
  const currencyOk = currency === null || currency === "toman" || currency === "rial";
  if (!themeOk) return invalid("invalid theme_override");
  if (!currencyOk) return invalid("invalid currency_override");
  return {
    ok: true,
    path: "/api/v1/auth/me/preferences",
    body: { theme_override: theme ?? null, currency_override: currency ?? null },
  };
}

export function buildUpdateAgencySettingsBody(raw: unknown): AccountRequest {
  const body = isRecord(raw) ? raw : {};
  const theme = body.default_theme;
  const currency = body.default_currency;
  if (theme !== "light" && theme !== "dark") return invalid("invalid default_theme");
  if (currency !== "toman" && currency !== "rial") return invalid("invalid default_currency");
  return {
    ok: true,
    path: "/api/v1/auth/agency-settings",
    body: { default_theme: theme, default_currency: currency },
  };
}