"use client";

import { useId, useState } from "react";
import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import type { ApiUser } from "@/lib/types";

type Props = {
  locale: Locale;
  t: Messages;
  path?: string;
  children?: React.ReactNode;
  variant?: "marketing" | "app";
  showNav?: boolean;
  user?: ApiUser;
};

export function Topbar({
  locale,
  t,
  path = "",
  children,
  variant = "app",
  showNav = variant === "app",
  user,
}: Props) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const sidebarId = useId();
  const closeSidebar = () => setSidebarOpen(false);

  const other: Locale = locale === "fa" ? "en" : "fa";
  const isListingsActive = path === "/listings" || path.startsWith("/listings/");

  const dashboardHref = `/${locale}/dashboard`;
  const filesHref = `/${locale}/files`;
  const listingsHref = `/${locale}/listings`;
  const usersHref = `/${locale}/users`;
  const neighborhoodsHref = `/${locale}/neighborhoods`;
  const settingsHref = `/${locale}/settings`;

  const reportsHref = `/${locale}/reports`;
  return (
    <>
      {showNav && variant === "app" && (
        <>
          {sidebarOpen && (
            <div className="app-sidebar-overlay" onClick={closeSidebar} aria-hidden="true" />
          )}

          <aside
            id={sidebarId}
            className={`app-sidebar${sidebarOpen ? " app-sidebar--open" : ""}`}
            aria-label={t.navigation.main}
          >
            <Link href={dashboardHref} className="app-sidebar__brand" onClick={closeSidebar}>
              {t.brand}
            </Link>

            <nav className="app-sidebar__nav" aria-label={t.navigation.main}>
              <section className="app-sidebar__section">
                <h2>{t.navigation.overviewSection}</h2>
                <Link
                  href={dashboardHref}
                  className="app-sidebar__link"
                  aria-current={path === "/dashboard" ? "page" : undefined}
                  onClick={closeSidebar}
                >
                  {t.navigation.dashboard}
                </Link>
              </section>

              <section className="app-sidebar__section">
                <h2>{t.navigation.propertySection}</h2>
                <Link href={filesHref} className="app-sidebar__link" aria-current={path.startsWith("/files") ? "page" : undefined} onClick={closeSidebar}>
                  {t.navigation.files}
                </Link>
                <Link href={usersHref} className="app-sidebar__link" aria-current={path.startsWith("/users") ? "page" : undefined} onClick={closeSidebar}>
                  {t.navigation.members}
                </Link>
                <Link href={neighborhoodsHref} className="app-sidebar__link" aria-current={path.startsWith("/neighborhoods") ? "page" : undefined} onClick={closeSidebar}>
                  {t.navigation.neighborhoods}
                </Link>
                <Link href={reportsHref} className="app-sidebar__link" aria-current={path.startsWith("/reports") ? "page" : undefined} onClick={closeSidebar}>
                  {t.navigation.reports}
                </Link>
              </section>

              <section className="app-sidebar__section">
                <Link href={listingsHref} className="app-sidebar__link" aria-current={isListingsActive ? "page" : undefined} onClick={closeSidebar}>
                  {t.navigation.listings}
                </Link>
              </section>

              <section className="app-sidebar__section">
                <h2>{t.navigation.settingsSection}</h2>
                <span className="app-sidebar__link is-disabled" aria-disabled="true">
                  {t.navigation.agencySettings}
                </span>
                <span className="app-sidebar__link is-disabled" aria-disabled="true">
                  {t.navigation.regionalSettings}
                </span>
              </section>
            </nav>

            {user && (
              <Link
                href={settingsHref}
                className="app-sidebar__user"
                aria-label={t.settings.openLabel}
                onClick={closeSidebar}
              >
                <span className="app-sidebar__user-avatar" aria-hidden="true">
                  {user.full_name.trim().charAt(0)}
                </span>
                <span className="app-sidebar__user-text">
                  <span className="app-sidebar__user-name">{user.full_name}</span>
                  <span className="app-sidebar__user-role">
                    {user.role === "manager" ? t.dashboard.roles.manager : t.dashboard.roles.advisor}
                  </span>
                </span>
              </Link>
            )}
          </aside>
        </>
      )}

      <header className={`topbar topbar--${variant}`}>
        {variant === "marketing" && (
          <>
            <Link href={`/${locale}`} className="brand">
              {t.brand}
            </Link>

            <nav className="marketing-nav" aria-label={t.navigation.main}>
              <Link href={`/${locale}#cities-coverage`}>
                {t.marketing.nav.cities}
              </Link>
              <Link href={`/${locale}#partner-agencies`}>
                {t.marketing.nav.partners}
              </Link>
            </nav>
          </>
        )}

        {showNav && variant === "app" && (
          <button
            type="button"
            className="app-sidebar-toggle"
            aria-expanded={sidebarOpen}
            aria-controls={sidebarId}
            onClick={() => setSidebarOpen((v) => !v)}
          >
            <span className="app-sidebar-toggle__bar" />
            <span className="app-sidebar-toggle__bar" />
            <span className="app-sidebar-toggle__bar" />
            <span className="app-sidebar-toggle__label">{t.navigation.main}</span>
          </button>
        )}

        <div className="actions">
          {children}

          {!user && variant === "app" && (
            <ThemeToggle label={t.theme.toggle} lightLabel={t.theme.light} darkLabel={t.theme.dark} />
          )}

          {variant === "marketing" && !user && (
            <Link className="btn btn-ghost" href={`/${locale}/login`}>
              {t.marketing.demoCta}
            </Link>
          )}
          
          {!user && (
            <Link className="btn" href={`/${other}${path}`} hrefLang={other}>
              {t.language.switchTo}
            </Link>
          )}
        </div>
      </header>
    </>
  );
}
