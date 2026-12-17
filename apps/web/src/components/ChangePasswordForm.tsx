"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { PasswordInput } from "@/components/PasswordInput";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";

type Props = {
  locale: Locale;
  t: Messages;
  /** Renders without its own title/intro, and on success shows an inline message
   * and stays on the page instead of redirecting to the dashboard. Used when the
   * form is embedded under a section heading of its own, e.g. on account settings. */
  bare?: boolean;
};

export function ChangePasswordForm({ locale, t, bare = false }: Props) {
  const router = useRouter();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setSuccess(null);
    if (!current || !next || !repeat) return setError(t.errors.required);
    if (next !== repeat) return setError(t.errors.mismatch);
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/auth/change-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ currentPassword: current, newPassword: next }),
      });
      if (res.status === 401) {
        router.replace(`/${locale}/login`);
        return;
      }
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        setError(errorText(t, body?.error?.code));
        return;
      }
      if (bare) {
        setCurrent("");
        setNext("");
        setRepeat("");
        setSuccess(t.account.passwordSaved);
        return;
      }
      router.replace(`/${locale}/dashboard`);
      router.refresh();
    } catch {
      setError(t.errors.unavailable);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className={bare ? "files-filter" : "card auth-card"} onSubmit={onSubmit} noValidate>
      {!bare && (
        <>
          <h1>{t.auth.changeTitle}</h1>
          <p className="muted">{t.auth.changeIntro}</p>
        </>
      )}

      <PasswordInput
        id="current-password"
        label={t.auth.currentPassword}
        value={current}
        onChange={setCurrent}
        autoComplete="current-password"
        showLabel={t.auth.showPassword}
        hideLabel={t.auth.hidePassword}
      />
      <PasswordInput
        id="new-password"
        label={t.auth.newPassword}
        value={next}
        onChange={setNext}
        autoComplete="new-password"
        showLabel={t.auth.showPassword}
        hideLabel={t.auth.hidePassword}
      />
      <p className="hint">{t.auth.passwordRules}</p>
      <PasswordInput
        id="repeat-password"
        label={t.auth.repeatPassword}
        value={repeat}
        onChange={setRepeat}
        autoComplete="new-password"
        showLabel={t.auth.showPassword}
        hideLabel={t.auth.hidePassword}
      />

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {success && (
        <p className="hint" role="status">
          {success}
        </p>
      )}

      <button
        type="submit"
        className={bare ? "files-btn files-btn--primary" : "btn btn-primary btn-block"}
        disabled={busy}
      >
        {busy ? t.auth.saving : t.auth.save}
      </button>
    </form>
  );
}
