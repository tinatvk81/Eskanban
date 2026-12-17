"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";
import type { ApiUser } from "@/lib/types";

type Props = { locale: Locale; t: Messages; user: ApiUser };

type Notice = { kind: "ok" | "error"; text: string } | null;

/** Self-service edit of the signed-in user's name and email. The phone number
 * is the login identifier and is shown read-only. */
export function AccountProfileForm({ locale, t, user }: Props) {
  const a = t.account;
  const router = useRouter();
  const [fullName, setFullName] = useState(user.full_name);
  const [email, setEmail] = useState(user.email ?? "");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const res = await fetch("/api/auth/profile", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: fullName, email }),
      });
      if (res.status === 401) {
        router.replace(`/${locale}/login`);
        return;
      }
      if (res.ok) {
        setNotice({ kind: "ok", text: a.saved });
        router.refresh();
        return;
      }
      let code: string | undefined;
      try {
        code = ((await res.json()) as { error?: { code?: string } })?.error?.code;
      } catch {
        /* non-JSON error body */
      }
      setNotice({ kind: "error", text: errorText(t, code) });
    } catch {
      setNotice({ kind: "error", text: errorText(t, "unavailable") });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="files-filter" onSubmit={submit}>
      <div className="files-grid">
        <label className="files-field">
          <span>{a.nameLabel}</span>
          <input
            type="text"
            required
            maxLength={120}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            autoComplete="name"
          />
        </label>
        <label className="files-field">
          <span>{a.phoneLabel}</span>
          <input type="tel" dir="ltr" value={user.phone} disabled readOnly />
        </label>
        <label className="files-field">
          <span>{a.emailLabel}</span>
          <input
            type="email"
            dir="ltr"
            maxLength={254}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder={a.emailPlaceholder}
            autoComplete="email"
          />
        </label>
      </div>
      <p className="hint">{a.phoneHint}</p>
      <div className="files-actions">
        <button type="submit" className="files-btn files-btn--primary" disabled={busy}>
          {busy ? a.saving : a.save}
        </button>
        {notice ? (
          <span role={notice.kind === "error" ? "alert" : "status"}>{notice.text}</span>
        ) : null}
      </div>
    </form>
  );
}
