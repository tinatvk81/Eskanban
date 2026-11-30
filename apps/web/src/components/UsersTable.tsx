"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { TempPasswordNotice } from "@/components/TempPasswordNotice";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import type { ApiUser } from "@/lib/types";
import { errorText } from "@/lib/errorText";
import { generateTempPassword } from "@/lib/tempPassword";

type Props = { locale: Locale; t: Messages; users: ApiUser[] };

type Notice = { text: string; temp?: string } | null;

/** Manager-only table of agency users with activate/deactivate and password reset. */
export function UsersTable({ locale, t, users }: Props) {
  const u = t.users;
  const router = useRouter();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice>(null);

  async function act(user: ApiUser, action: "activate" | "deactivate" | "reset-password") {
    if (action === "deactivate" && !window.confirm(u.confirmDeactivate)) return;
    if (action === "reset-password" && !window.confirm(u.confirmReset)) return;

    const password = action === "reset-password" ? generateTempPassword() : undefined;
    setBusyId(user.id);
    setNotice(null);
    try {
      const res = await fetch(`/api/users/${user.id}/${action}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(password ? { new_password: password } : {}),
      });
      if (res.status === 401) {
        router.replace(`/${locale}/login`);
        return;
      }
      if (res.ok) {
        const text =
          action === "activate" ? u.reactivated : action === "deactivate" ? u.deactivatedMsg : u.resetDone;
        setNotice({ text, temp: password });
        router.refresh();
        return;
      }
      let code: string | undefined;
      try {
        code = ((await res.json()) as { error?: { code?: string } })?.error?.code;
      } catch {
        /* non-JSON error body */
      }
      setNotice({ text: errorText(t, code) });
    } catch {
      setNotice({ text: errorText(t, "unavailable") });
    } finally {
      setBusyId(null);
    }
  }

  if (users.length === 0) return <p className="files-muted">{u.empty}</p>;

  return (
    <div className="users-block">
      {notice ? (
        notice.temp ? (
          <TempPasswordNotice t={t} password={notice.temp} />
        ) : (
          <p className="alert" role="status">
            {notice.text}
          </p>
        )
      ) : null}
      <div className="users-scroll" role="region" aria-label={u.listHeading} tabIndex={0}>
        <table className="users-table">
          <thead>
            <tr>
              <th scope="col">{u.colName}</th>
              <th scope="col">{u.colPhone}</th>
              <th scope="col">{u.colEmail}</th>
              <th scope="col">{u.colRole}</th>
              <th scope="col">{u.colStatus}</th>
              <th scope="col">{u.colActions}</th>
            </tr>
          </thead>
          <tbody>
            {users.map((user) => (
              <tr key={user.id} data-active={user.is_active}>
                <td>
                  {user.full_name}
                  {user.is_active ? null : <span className="users-badge users-badge--off">{u.statusInactive}</span>}
                </td>
                <td dir="ltr">{user.phone}</td>
                <td dir="ltr">{user.email ?? "—"}</td>
                <td>{user.role === "manager" ? u.roleManager : u.roleAdvisor}</td>
                <td>{user.is_active ? u.statusActive : u.statusInactive}</td>
                <td className="users-actions">
                  {user.is_active ? (
                    <button
                      type="button"
                      className="files-btn files-btn--danger"
                      disabled={busyId === user.id}
                      onClick={() => act(user, "deactivate")}
                    >
                      {u.deactivate}
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="files-btn"
                      disabled={busyId === user.id}
                      onClick={() => act(user, "activate")}
                    >
                      {u.activate}
                    </button>
                  )}
                  <button
                    type="button"
                    className="files-btn"
                    disabled={busyId === user.id}
                    onClick={() => act(user, "reset-password")}
                  >
                    {u.resetPassword}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}