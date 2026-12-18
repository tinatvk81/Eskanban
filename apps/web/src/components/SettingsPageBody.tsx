"use client";

import { useState } from "react";
import { AccountProfileForm } from "@/components/AccountProfileForm";
import { ChangePasswordForm } from "@/components/ChangePasswordForm";
import { LogoutButton } from "@/components/LogoutButton";
import { ThemeToggle } from "@/components/ThemeToggle";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import type { ApiUser } from "@/lib/types";

type Props = {
  locale: Locale;
  t: Messages;
  path: string;
  user: ApiUser;
};

type Tab = "workspace" | "personal";

export function SettingsPageBody({ locale, t, path, user }: Props) {
  const isManager = user.role === "manager";
  const [tab, setTab] = useState<Tab>("personal");
  const [displayRole, setDisplayRole] = useState<"manager" | "advisor">(user.role);
  const s = t.settings;
  const other: Locale = locale === "fa" ? "en" : "fa";

  return (
    <>
      <div className="modal__tabs" role="tablist">
        {isManager ? (
          <button
            type="button"
            role="tab"
            aria-selected={tab === "workspace"}
            className={`modal__tab${tab === "workspace" ? " is-active" : ""}`}
            onClick={() => setTab("workspace")}
          >
            {s.tabs.workspace}
          </button>
        ) : null}
        <button
          type="button"
          role="tab"
          aria-selected={tab === "personal"}
          className={`modal__tab${tab === "personal" ? " is-active" : ""}`}
          onClick={() => setTab("personal")}
        >
          {s.tabs.personal}
        </button>
      </div>

      <div className="modal__body">
        {tab === "workspace" ? (
          <section className="modal__section">
            <label className="files-field">
              <span>{s.workspace.displayRoleLabel}</span>
              <select
                value={displayRole}
                onChange={(e) => setDisplayRole(e.target.value as "manager" | "advisor")}
              >
                <option value="manager">{t.dashboard.roles.manager}</option>
                <option value="advisor">{t.dashboard.roles.advisor}</option>
              </select>
            </label>
            <p className="hint">{s.workspace.displayRoleHint}</p>
          </section>
        ) : (
          <>
            <section className="modal__section">
              <div className="modal__row">
                <span>{s.personal.languageLabel}</span>
                <a className="btn" href={`/${other}${path}`} hrefLang={other}>
                  {t.language.switchTo}
                </a>
              </div>
              <div className="modal__row">
                <span>{s.personal.themeLabel}</span>
                <ThemeToggle label={t.theme.toggle} lightLabel={t.theme.light} darkLabel={t.theme.dark} />
              </div>
            </section>

            <section className="modal__section">
              <h3>{t.account.profileHeading}</h3>
              <p className="hint">
                {t.dashboard.role}: {user.role === "manager" ? t.dashboard.roles.manager : t.dashboard.roles.advisor}
              </p>
              <AccountProfileForm locale={locale} t={t} user={user} />
            </section>

            <section className="modal__section">
              <h3>{t.account.securityHeading}</h3>
              <ChangePasswordForm locale={locale} t={t} bare />
            </section>

            <section className="modal__section modal__section--logout">
              <LogoutButton locale={locale} label={t.auth.logout} />
            </section>
          </>
        )}
      </div>
    </>
  );
}
