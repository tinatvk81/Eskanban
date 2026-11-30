"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { TempPasswordNotice } from "@/components/TempPasswordNotice";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";
import { generateTempPassword } from "@/lib/tempPassword";

type Props = { locale: Locale; t: Messages };

type Notice = { kind: "ok" | "error"; text: string; temp?: string } | null;

/** Manager-only form to add an agency user; a temporary password is generated, never typed. */
export function AddUserForm({ locale, t }: Props) {
  const u = t.users;
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"advisor" | "manager">("advisor");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    const password = generateTempPassword();
    try {
      const res = await fetch("/api/users", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: fullName,
          phone,
          email: email || undefined,
          role,
          password,
        }),
      });
      if (res.status === 401) {
        router.replace(`/${locale}/login`);
        return;
      }
      if (res.ok) {
        setFullName("");
        setPhone("");
        setEmail("");
        setRole("advisor");
        setNotice({ kind: "ok", text: u.created, temp: password });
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
    <form className="files-filter users-add" onSubmit={submit}>
      <div className="files-grid">
        <label className="files-field">
          <span>{u.nameLabel}</span>
          <input
            type="text"
            required
            maxLength={120}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            autoComplete="off"
          />
        </label>
        <label className="files-field">
          <span>{u.phoneLabel}</span>
          <input
            type="tel"
            required
            dir="ltr"
            maxLength={32}
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder={u.phonePlaceholder}
            autoComplete="off"
          />
        </label>
        <label className="files-field">
          <span>{u.emailLabel}</span>
          <input
            type="email"
            dir="ltr"
            maxLength={254}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder={u.emailPlaceholder}
            autoComplete="off"
          />
        </label>
        <label className="files-field">
          <span>{u.roleLabel}</span>
          <select value={role} onChange={(e) => setRole(e.target.value === "manager" ? "manager" : "advisor")}>
            <option value="advisor">{u.roleAdvisor}</option>
            <option value="manager">{u.roleManager}</option>
          </select>
        </label>
      </div>
      <div className="files-actions">
        <button type="submit" className="files-btn files-btn--primary" disabled={busy}>
          {busy ? u.adding : u.addButton}
        </button>
        {notice ? (
          <span role={notice.kind === "error" ? "alert" : "status"}>{notice.text}</span>
        ) : null}
      </div>
      {notice?.temp ? <TempPasswordNotice t={t} password={notice.temp} /> : null}
    </form>
  );
}