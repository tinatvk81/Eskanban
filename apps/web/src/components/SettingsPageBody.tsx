"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AccountProfileForm } from "@/components/AccountProfileForm";
import { ChangePasswordForm } from "@/components/ChangePasswordForm";
import { LogoutButton } from "@/components/LogoutButton";
import { ThemeToggle } from "@/components/ThemeToggle";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import type { ApiAgency, ApiUser } from "@/lib/types";

type Props = {
  locale: Locale;
  t: Messages;
  path: string;
  user: ApiUser;
  agency: ApiAgency;
};

type Tab = "workspace" | "personal";

export function SettingsPageBody({ locale, t, path, user, agency }: Props) {
  const isManager = user.role === "manager";
  const [tab, setTab] = useState<Tab>("personal");
  const [displayRole, setDisplayRole] = useState<"manager" | "advisor">(user.role);
  const router = useRouter();
  const s = t.settings;
  const other: Locale = locale === "fa" ? "en" : "fa";

  const effectiveTheme = user.theme_override ?? agency.default_theme;
  const effectiveCurrency = user.currency_override ?? agency.default_currency;

  const [currency, setCurrency] = useState<"toman" | "rial">(effectiveCurrency);
  const [currencyBusy, setCurrencyBusy] = useState(false);

  const [agencyTheme, setAgencyTheme] = useState<"light" | "dark">(agency.default_theme);
  const [agencyCurrency, setAgencyCurrency] = useState<"toman" | "rial">(agency.default_currency);
  const [agencyBusy, setAgencyBusy] = useState(false);
  const [agencyNotice, setAgencyNotice] = useState<string | null>(null);

  async function persistPreferences(partial: { theme_override?: "light" | "dark" | null; currency_override?: "toman" | "rial" | null }) {
    await fetch("/api/auth/preferences", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        theme_override: user.theme_override ?? null,
        currency_override: user.currency_override ?? null,
        ...partial,
      }),
    });
  }

  async function onThemePersist(next: "light" | "dark") {
    await persistPreferences({ theme_override: next });
  }

  async function onCurrencyChange(next: "toman" | "rial") {
    setCurrency(next);
    setCurrencyBusy(true);
    try {
      await persistPreferences({ currency_override: next });
      router.refresh();
    } finally {
      setCurrencyBusy(false);
    }
  }

  async function saveAgencySettings() {
    setAgencyBusy(true);
    setAgencyNotice(null);
    try {
      const res = await fetch("/api/auth/agency-settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ default_theme: agencyTheme, default_currency: agencyCurrency }),
      });
      setAgencyNotice(res.ok ? s.workspace.saved : t.errors.generic);
      if (res.ok) router.refresh();
    } catch {
      setAgencyNotice(t.errors.unavailable);
    } finally {
      setAgencyBusy(false);
    }
  }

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
          <>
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

            <section className="modal__section">
              <h3>{s.workspace.agencySettingsHeading}</h3>
              <p className="hint">{s.workspace.agencySettingsIntro}</p>
              <label className="files-field">
                <span>{s.workspace.defaultThemeLabel}</span>
                <select value={agencyTheme} onChange={(e) => setAgencyTheme(e.target.value as "light" | "dark")}>
                  <option value="dark">{t.theme.dark}</option>
                  <option value="light">{t.theme.light}</option>
                </select>
              </label>
              <label className="files-field">
                <span>{s.workspace.defaultCurrencyLabel}</span>
                <select value={agencyCurrency} onChange={(e) => setAgencyCurrency(e.target.value as "toman" | "rial")}>
                  <option value="toman">{s.currencyOptions.toman}</option>
                  <option value="rial">{s.currencyOptions.rial}</option>
                </select>
              </label>
              <div className="files-actions">
                <button type="button" className="files-btn files-btn--primary" onClick={saveAgencySettings} disabled={agencyBusy}>
                  {agencyBusy ? s.workspace.saving : s.workspace.save}
                </button>
                {agencyNotice ? <span role="status">{agencyNotice}</span> : null}
              </div>
            </section>
          </>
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
                <ThemeToggle
                  label={t.theme.toggle}
                  lightLabel={t.theme.light}
                  darkLabel={t.theme.dark}
                  initialTheme={effectiveTheme}
                  onPersist={onThemePersist}
                />
              </div>
              <label className="files-field">
                <span>{s.personal.currencyLabel}</span>
                <select
                  value={currency}
                  onChange={(e) => onCurrencyChange(e.target.value as "toman" | "rial")}
                  disabled={currencyBusy}
                >
                  <option value="toman">{s.currencyOptions.toman}</option>
                  <option value="rial">{s.currencyOptions.rial}</option>
                </select>
              </label>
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