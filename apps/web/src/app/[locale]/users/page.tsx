import { notFound, redirect } from "next/navigation";
import { AddUserForm } from "@/components/AddUserForm";
import { Topbar } from "@/components/Topbar";
import { UsersTable } from "@/components/UsersTable";
import "@/styles/users.css";
import { isLocale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { apiFetch } from "@/lib/api";
import type { ApiUser } from "@/lib/types";
import { getCurrentUser, getSessionToken } from "@/lib/session";

/** Manager-only user management (F5). Advisors get a 404, exactly like an unknown route. */
export default async function UsersPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getMessages(locale);

  const current = await getCurrentUser();
  if (current.status === "unauthenticated") redirect(`/${locale}/login`);
  if (current.status === "unavailable") {
    return (
      <main className="container">
        <Topbar locale={locale} t={t} path="/users" />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }
  if (current.data.user.must_change_password) redirect(`/${locale}/change-password`);
  if (current.data.user.role !== "manager") notFound();

  const token = (await getSessionToken()) ?? undefined;
  const list = await apiFetch<ApiUser[]>("/api/v1/users", { token });
  if (!list.ok && list.status === 401) redirect(`/${locale}/login`);

  const u = t.users;
  const activeCount = list.ok ? list.data.filter((user) => user.is_active).length : 0;
  const seatLimit = current.data.agency.seat_limit;
  const freeSeats = Math.max(0, seatLimit - activeCount);
  const fmt = new Intl.NumberFormat(locale === "fa" ? "fa-IR" : "en-US");

  return (
    <main className="container users-page">
            <Topbar locale={locale} t={t} path="/users" user={current.data.user} />
            <h1>{u.title}</h1>
      <p className="page-intro">{u.intro}</p>

      <section className="users-seats" aria-label={u.seatsSummary}>
        <p data-testid="seats-summary">
          {u.seatsSummary.replace("{active}", fmt.format(activeCount)).replace("{limit}", fmt.format(seatLimit))}
        </p>
        <p className={freeSeats === 0 ? "users-seats__full" : "users-seats__free"} data-testid="seats-remaining">
          {freeSeats === 0 ? u.seatsFull : u.seatsFree.replace("{n}", fmt.format(freeSeats))}
        </p>
      </section>

      <section className="users-section" aria-labelledby="users-add-title">
        <h2 id="users-add-title">{u.addHeading}</h2>
        <p>{u.addIntro}</p>
        <AddUserForm locale={locale} t={t} />
      </section>

      <section className="users-section" aria-labelledby="users-list-title">
        <h2 id="users-list-title">{u.listHeading}</h2>
        {list.ok ? (
          <UsersTable locale={locale} t={t} users={list.data} />
        ) : (
          <p className="alert" role="alert">{t.errors.unavailable}</p>
        )}
      </section>
    </main>
  );
}