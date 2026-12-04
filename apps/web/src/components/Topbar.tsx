import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";

type Props = {
  locale: Locale;
  t: Messages;
  path?: string;
  children?: React.ReactNode;
  variant?: "marketing" | "app";
  showNav?: boolean;
};

export function Topbar({
  locale,
  t,
  path = "",
  children,
  variant = "app",
  showNav = variant === "app",
}: Props) {
  const other: Locale = locale === "fa" ? "en" : "fa";
  const isListingsActive = path === "/listings" || path.startsWith("/listings/");

  const dashboardHref = `/${locale}/dashboard`;
  const filesHref = `/${locale}/files`;
  const listingsHref = `/${locale}/listings`;
  const usersHref = `/${locale}/users`;
  const neighborhoodsHref = `/${locale}/neighborhoods`;
  const collectedHref = `/${locale}/listings/collected`;

  return (
    <>
      {showNav && variant === "app" && (
        <aside className="app-sidebar" aria-label={t.navigation.main}>
          <Link href={dashboardHref} className="app-sidebar__brand">
            {t.brand}
          </Link>

          <nav className="app-sidebar__nav" aria-label={t.navigation.main}>
            <section className="app-sidebar__section">
              <h2>{t.navigation.overviewSection}</h2>
              <Link
                href={dashboardHref}
                className="app-sidebar__link"
                aria-current={path === "/dashboard" ? "page" : undefined}
              >
                {t.navigation.dashboard}
              </Link>
            </section>

            <section className="app-sidebar__section">
              <h2>{t.navigation.propertySection}</h2>
              <Link
                href={filesHref}
                className="app-sidebar__link"
                aria-current={path.startsWith("/files") ? "page" : undefined}
              >
                {t.navigation.files}
              </Link>
              <Link
                href={usersHref}
                className="app-sidebar__link"
                aria-current={path.startsWith("/users") ? "page" : undefined}
              >
                {t.navigation.members}
              </Link>
              <Link
                href={neighborhoodsHref}
                className="app-sidebar__link"
                aria-current={path.startsWith("/neighborhoods") ? "page" : undefined}
              >
                {t.navigation.neighborhoods}
              </Link>
            </section>

            <section className="app-sidebar__section">
              <h2>{t.navigation.listingsSection}</h2>
              <Link
                href={listingsHref}
                className="app-sidebar__link"
                aria-current={isListingsActive ? "page" : undefined}
              >
                {t.navigation.listings}
              </Link>
              <div className="app-sidebar__subnav">
                <Link href={`${collectedHref}?source=divar`} className="app-sidebar__sublink">
                  {t.listings.collected.sources.divar}
                </Link>
                <Link href={`${collectedHref}?source=sheypoor`} className="app-sidebar__sublink">
                  {t.listings.collected.sources.sheypoor}
                </Link>
                <Link href={`${collectedHref}?source=ihome`} className="app-sidebar__sublink">
                  {t.listings.collected.sources.ihome}
                </Link>
                <Link href={`${collectedHref}?source=kilid`} className="app-sidebar__sublink">
                  {t.listings.collected.sources.kilid}
                </Link>
              </div>
            </section>

            <section className="app-sidebar__section">
              <h2>{t.navigation.settingsSection}</h2>
              <span className="app-sidebar__link is-disabled" aria-disabled="true">
                {t.navigation.agencySettings}
              </span>
              <span className="app-sidebar__link is-disabled" aria-disabled="true">
                {t.navigation.accountSettings}
              </span>
              <span className="app-sidebar__link is-disabled" aria-disabled="true">
                {t.navigation.regionalSettings}
              </span>
            </section>
          </nav>
        </aside>
      )}

      <header className={`topbar topbar--${variant}`}>
        {variant === "marketing" && (
          <Link href={`/${locale}`} className="brand">
            {t.brand}
          </Link>
        )}

        <div className="actions">
          {children}

          {variant === "app" && (
            <ThemeToggle
              label={t.theme.toggle}
              lightLabel={t.theme.light}
              darkLabel={t.theme.dark}
            />
          )}

          <Link className="btn" href={`/${other}${path}`} hrefLang={other}>
            {t.language.switchTo}
          </Link>
        </div>
      </header>
    </>
  );
}
