import { notFound, redirect } from "next/navigation";
import Link from "next/link";
import { DashboardAdvisorFilter } from "@/components/DashboardAdvisorFilter";
import { Pagination } from "@/components/Pagination";
import { Topbar } from "@/components/Topbar";
import type { AdvisorOption } from "@/components/PropertyActions";
import { isLocale, type Locale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { apiFetch, type ApiResult } from "@/lib/api";
import { errorText } from "@/lib/errorText";
import { formatArea, formatBannerDate, formatNumber, labelOf } from "@/lib/format";
import type { PropertyList, PropertyRow, PropertyStats, VocabMap } from "@/lib/propertyTypes";
import { getCurrentUser, getSessionToken } from "@/lib/session";
import type { ApiUser } from "@/lib/types";

type SearchParams = Record<string, string | string[] | undefined>;

const TABLE_PAGE_SIZE = 5;
const RECENT_COUNT = 4;
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const first = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

const parsePage = (raw: string | string[] | undefined) => {
  const value = first(raw) ?? "";
  const n = Number.parseInt(/^\d{1,6}$/.test(value) ? value : "", 10);
  return Number.isFinite(n) && n > 0 ? n : 1;
};

const lang = (locale: string) => (locale === "fa" ? "fa" : "en");

/** «آپارتمان وکیل‌آباد» — the file list has no title column, so the dashboard composes one. */
function propertyTitle(row: PropertyRow, vocab: VocabMap, locale: Locale): string {
  const base =
    row.property_types.map((k) => labelOf(vocab.property_types, k, locale)).join("، ") ||
    labelOf(vocab.deal_types, row.deal_type, locale);
  const place = row.district || row.city?.name || "";
  return place ? `${base} ${place}` : base;
}

function relativeTime(
  iso: string,
  now: Date,
  locale: string,
  t: ReturnType<typeof getMessages>,
): string {
  const days = Math.floor((now.getTime() - new Date(iso).getTime()) / 86_400_000);
  const r = t.dashboard.relative;
  if (days < 1) return r.today;
  if (days === 1) return r.yesterday;
  if (days < 7) return r.daysAgo.replace("{n}", formatNumber(days, lang(locale), 0));
  return r.weeksAgo.replace("{n}", formatNumber(Math.floor(days / 7), lang(locale), 0));
}

export default async function DashboardPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams?: Promise<SearchParams>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getMessages(locale);

  const current = await getCurrentUser();
  if (current.status === "unauthenticated") redirect(`/${locale}/login`);
  if (current.status === "unavailable") {
    return (
      <main className="container">
        <Topbar locale={locale} t={t} path="/dashboard" />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }

  const { user } = current.data;
  if (user.must_change_password) redirect(`/${locale}/change-password`);

  const token = (await getSessionToken()) ?? undefined;
  const isManager = user.role === "manager";

  const query = searchParams ? await searchParams : {};
  const page = parsePage(query.page);
  const advisorParam = first(query.advisor) ?? "";
  const advisorId = isManager && UUID_RE.test(advisorParam) ? advisorParam : "";

  const tableQuery = new URLSearchParams({
    status: "any",
    sort_by: "created_at",
    order: "desc",
    page: String(page),
    page_size: String(TABLE_PAGE_SIZE),
  });
  if (advisorId) tableQuery.set("owner_user_id", advisorId);
  const recentQuery =
    `status=any&sort_by=created_at&order=desc&page=1&page_size=${RECENT_COUNT}`;

  const [statsResult, listResult, recentResult, vocabResult, usersResult] = await Promise.all([
    apiFetch<PropertyStats>("/api/v1/properties/stats", { token }),
    apiFetch<PropertyList>(`/api/v1/properties?${tableQuery.toString()}`, { token }),
    apiFetch<PropertyList>(`/api/v1/properties?${recentQuery}`, { token }),
    apiFetch<VocabMap>("/api/v1/vocab", { token }),
    isManager ? apiFetch<ApiUser[]>("/api/v1/users", { token }) : Promise.resolve(null),
  ]);

  if ([statsResult, listResult, recentResult, vocabResult].some((r) => !r.ok && r.status === 401)) {
    redirect(`/${locale}/login`);
  }

  const vocab: VocabMap = vocabResult.ok ? vocabResult.data : {};
  const statsData = statsResult.ok ? statsResult.data : null;
  const listData = listResult.ok ? listResult.data : null;
  const recentData = recentResult.ok ? recentResult.data : null;
  const advisors: AdvisorOption[] =
    usersResult && usersResult.ok
      ? usersResult.data
          .filter((u) => u.is_active)
          .map((u) => ({ id: u.id, full_name: u.full_name }))
      : [];

  const formatCount = (value: number) => formatNumber(value, lang(locale), 0);
  const cards = statsData
    ? [
        {
          key: "total",
          label: t.dashboard.cards.totalFiles,
          hint: t.dashboard.cards.totalFilesHint,
          value: statsData.total_files,
        },
        {
          key: "active",
          label: t.dashboard.cards.active,
          hint: t.dashboard.cards.activeHint.replace(
            "{percent}",
            formatCount(
              statsData.total_files > 0
                ? Math.round((statsData.total_active / statsData.total_files) * 100)
                : 0,
            ),
          ),
          value: statsData.total_active,
        },
        {
          key: "inactive",
          label: t.dashboard.cards.inactive,
          hint: t.dashboard.cards.inactiveHint,
          value: statsData.total_inactive,
        },
        {
          key: "week",
          label: t.dashboard.cards.newThisWeek,
          hint: t.dashboard.cards.newThisWeekHint,
          value: statsData.new_this_week,
        },
      ]
    : [];

  type FetchFailure = Extract<ApiResult<unknown>, { ok: false }>;
  const requestError = (r: FetchFailure) =>
    r.status === 503 ? t.errors.unavailable : errorText(t, r.error.code, r.retryAfter);
  const statsError = statsResult.ok ? null : requestError(statsResult);
  const listError = listResult.ok ? null : requestError(listResult);

  const shownFrom =
    listData && listData.items.length > 0 ? (listData.page - 1) * listData.page_size + 1 : 0;
  const shownTo =
    listData && listData.items.length > 0 ? shownFrom + listData.items.length - 1 : 0;

  const dashHref = (p: number) => {
    const qs = new URLSearchParams();
    if (p > 1) qs.set("page", String(p));
    if (advisorId) qs.set("advisor", advisorId);
    const encoded = qs.toString();
    return `/${locale}/dashboard${encoded ? `?${encoded}` : ""}`;
  };

  const now = new Date();
  const firstName = user.full_name.trim().split(/\s+/)[0] || user.full_name;

  return (
    <main className="container dashboard-page">
      <Topbar locale={locale} t={t} path="/dashboard" user={current.data.user} />

      <header className="dash-head">
        <h1>{t.dashboard.pageTitle}</h1>
        <p>{t.dashboard.pageSubtitle}</p>
      </header>

      <section className="dash-banner">
        <p className="dash-banner-date">
          <span aria-hidden="true">📅</span>
          <time dateTime={now.toISOString().slice(0, 10)} aria-label={t.dashboard.bannerDateLabel}>
            {formatBannerDate(now, lang(locale))}
          </time>
        </p>
        <h2>
          {firstName}، {t.dashboard.welcome}!
        </h2>
        <p>{t.dashboard.bannerMessage}</p>
      </section>

      <section className="dash-cards" aria-label={t.dashboard.cards.totalFiles}>
        {statsError ? (
          <p className="alert" role="alert">{statsError}</p>
        ) : (
          cards.map((card) => (
            <article className="dash-card" key={card.key}>
              <h3>{card.label}</h3>
              <p className="dash-card-value" dir="auto">{formatCount(card.value)}</p>
              <p className="dash-card-hint">{card.hint}</p>
            </article>
          ))
        )}
      </section>

      <div className="dash-columns">
        <section className="card dash-list" aria-labelledby="dash-list-title">
          <div className="dash-list-head">
            <div>
              <h2 id="dash-list-title">{t.dashboard.listTitle}</h2>
              <p className="dash-list-sub">{t.dashboard.listSubtitle}</p>
            </div>
            {isManager && advisors.length > 0 ? (
              <DashboardAdvisorFilter
                action={`/${locale}/dashboard`}
                label={t.dashboard.advisorFilterLabel}
                allLabel={t.dashboard.allAdvisors}
                value={advisorId}
                advisors={advisors}
              />
            ) : null}
          </div>

          {listError ? (
            <p className="alert" role="alert">{listError}</p>
          ) : listData === null || listData.items.length === 0 ? (
            <p className="dash-empty">{t.dashboard.tableEmpty}</p>
          ) : (
            <>
              <div className="dash-table-wrap">
                <table className="dash-table">
                  <thead>
                    <tr>
                      <th scope="col">{t.dashboard.columns.title}</th>
                      <th scope="col">{t.dashboard.columns.neighborhood}</th>
                      <th scope="col">{t.dashboard.columns.area}</th>
                      <th scope="col">{t.dashboard.columns.status}</th>
                      <th scope="col">{t.dashboard.columns.advisor}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {listData.items.map((row) => {
                      const areaText =
                        row.main_area_m2 === null || row.main_area_m2 === undefined
                          ? null
                          : formatArea(row.main_area_m2, lang(locale), t.dashboard.areaUnit);
                      const dealLabel = labelOf(vocab.deal_types, row.deal_type, locale);
                      const statusKey = row.status as keyof typeof t.files.statusOptions;
                      return (
                        <tr key={row.id}>
                          <td>
                            <Link href={`/${locale}/files/${row.id}`} className="dash-row-title">
                              {propertyTitle(row, vocab, locale)}
                            </Link>
                            <p className="dash-row-sub">
                              {areaText === null
                                ? dealLabel
                                : `${dealLabel}${t.dashboard.dealSeparator}${areaText}`}
                            </p>
                          </td>
                          <td>{row.district || "—"}</td>
                          <td>{areaText ?? "—"}</td>
                          <td>
                            <span className={`dash-badge dash-badge--${row.status}`}>
                              {t.files.statusOptions[statusKey] ?? row.status}
                            </span>
                          </td>
                          <td>{row.owner.full_name}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="dash-list-foot">
                <p className="dash-showing">
                  {t.dashboard.showing
                    .replace("{from}", formatCount(shownFrom))
                    .replace("{to}", formatCount(shownTo))
                    .replace("{total}", formatCount(listData.total))}
                </p>
                <Pagination
                  locale={lang(locale)}
                  t={t}
                  page={listData.page}
                  totalPages={listData.total_pages}
                  makeHref={dashHref}
                />
              </div>
            </>
          )}
        </section>

        {recentData ? (
          <aside className="card dash-recent" aria-labelledby="dash-recent-title">
            <h2 id="dash-recent-title">{t.dashboard.recentTitle}</h2>
            <p className="dash-list-sub">{t.dashboard.recentSubtitle}</p>
            {recentData.items.length === 0 ? (
              <p className="dash-empty">{t.dashboard.recentEmpty}</p>
            ) : (
              <ul className="dash-recent-list">
                {recentData.items.map((row) => (
                  <li key={row.id} className="dash-recent-item">
                    <Link href={`/${locale}/files/${row.id}`} className="dash-row-title">
                      {propertyTitle(row, vocab, locale)}
                    </Link>
                    <span className="dash-recent-time">
                      {relativeTime(row.created_at, now, locale, t)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <Link href={`/${locale}/files`} className="dash-recent-link">
              {t.dashboard.viewFiles} <span aria-hidden="true">←</span>
            </Link>
          </aside>
        ) : null}
      </div>
    </main>
  );
}
