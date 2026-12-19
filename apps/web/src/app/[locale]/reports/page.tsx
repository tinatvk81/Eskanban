import { notFound, redirect } from "next/navigation";
import { DashboardAdvisorFilter } from "@/components/DashboardAdvisorFilter";
import { ReportsRangeFilter } from "@/components/ReportsRangeFilter";
import { ReportsTimeline } from "@/components/ReportsTimeline";
import { Topbar } from "@/components/Topbar";
import type { AdvisorOption } from "@/components/PropertyActions";
import { isLocale, type Locale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { apiFetch } from "@/lib/api";
import { errorText } from "@/lib/errorText";
import { formatNumber } from "@/lib/format";
import type { PropertyStats, PropertyTimeline } from "@/lib/propertyTypes";
import { getCurrentUser, getSessionToken } from "@/lib/session";
import type { ApiUser } from "@/lib/types";

type SearchParams = Record<string, string | string[] | undefined>;

const RANGE_OPTIONS = [1, 7, 30, 60, 90, 365] as const;
const DEFAULT_RANGE = 7;
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const first = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const lang = (locale: string) => (locale === "fa" ? "fa" : "en");

function parseRange(raw: string | string[] | undefined): number {
  const n = Number.parseInt(first(raw) ?? "", 10);
  return (RANGE_OPTIONS as readonly number[]).includes(n) ? n : DEFAULT_RANGE;
}

export default async function ReportsPage({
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
        <Topbar locale={locale} t={t} path="/reports" />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }

  const { user } = current.data;
  if (user.must_change_password) redirect(`/${locale}/change-password`);

  const token = (await getSessionToken()) ?? undefined;
  const isManager = user.role === "manager";

  const query = searchParams ? await searchParams : {};
  const days = parseRange(query.days);
  const advisorParam = first(query.advisor) ?? "";
  const advisorId = isManager && UUID_RE.test(advisorParam) ? advisorParam : "";

  const timelineQuery = new URLSearchParams({ days: String(days) });
  if (advisorId) timelineQuery.set("owner_user_id", advisorId);

  const [statsResult, timelineResult, usersResult] = await Promise.all([
    apiFetch<PropertyStats>("/api/v1/properties/stats", { token }),
    apiFetch<PropertyTimeline>(
      `/api/v1/properties/stats/timeline?${timelineQuery.toString()}`,
      { token },
    ),
    isManager ? apiFetch<ApiUser[]>("/api/v1/users", { token }) : Promise.resolve(null),
  ]);

  if ([statsResult, timelineResult].some((r) => !r.ok && r.status === 401)) {
    redirect(`/${locale}/login`);
  }

  const statsData = statsResult.ok ? statsResult.data : null;
  const timelineData = timelineResult.ok ? timelineResult.data : null;
  const advisors: AdvisorOption[] =
    usersResult && usersResult.ok
      ? usersResult.data.filter((u) => u.is_active).map((u) => ({ id: u.id, full_name: u.full_name }))
      : [];

  const formatCount = (value: number) => formatNumber(value, lang(locale), 0);
  const cards = statsData
    ? [
        { key: "total", label: t.reports.cards.totalFiles, value: statsData.total_files },
        {
          key: "active",
          label: t.reports.cards.active,
          hint: t.reports.cards.activeHint.replace(
            "{percent}",
            formatCount(
              statsData.total_files > 0
                ? Math.round((statsData.total_active / statsData.total_files) * 100)
                : 0,
            ),
          ),
          value: statsData.total_active,
        },
        { key: "inactive", label: t.reports.cards.inactive, value: statsData.total_inactive },
        { key: "week", label: t.reports.cards.newThisWeek, value: statsData.new_this_week },
      ]
    : [];

  const statsError = statsResult.ok ? null : errorText(t, (statsResult as { error: { code: string } }).error.code, null);
  const timelineError = timelineResult.ok
    ? null
    : errorText(t, (timelineResult as { error: { code: string } }).error.code, null);

  const reportsHref = (extra: Record<string, string>) => {
    const qs = new URLSearchParams({ days: String(days), ...(advisorId ? { advisor: advisorId } : {}), ...extra });
    return `/${locale}/reports?${qs.toString()}`;
  };

  return (
    <main className="container dashboard-page">
      <Topbar locale={locale} t={t} path="/reports" user={current.data.user} />

      <header className="dash-head">
        <h1>{t.reports.pageTitle}</h1>
        <p>{t.reports.pageSubtitle}</p>
      </header>

      <section className="dash-cards" aria-label={t.reports.pageTitle}>
        {statsError ? (
          <p className="alert" role="alert">{statsError}</p>
        ) : (
          cards.map((card) => (
            <article className="dash-card" key={card.key}>
              <h3>{card.label}</h3>
              <p className="dash-card-value" dir="auto">{formatCount(card.value)}</p>
              {"hint" in card && card.hint ? <p className="dash-card-hint">{card.hint}</p> : null}
            </article>
          ))
        )}
      </section>

      <section className="card dash-list" aria-labelledby="reports-timeline-title">
        <div className="dash-list-head">
          <div>
            <h2 id="reports-timeline-title">{t.reports.timelineTitle}</h2>
            <p className="dash-list-sub">{t.reports.timelineSubtitle}</p>
          </div>
          <div className="reports-filters">
            <ReportsRangeFilter
              action={`/${locale}/reports`}
              label={t.reports.rangeFilterLabel}
              value={days}
              options={RANGE_OPTIONS.map((d) => ({ value: d, label: t.reports.rangeOptions[String(d) as "1" | "7" | "30" | "60" | "90" | "365"] }))}
            />
            {isManager && advisors.length > 0 ? (
              <DashboardAdvisorFilter
                action={`/${locale}/reports`}
                label={t.dashboard.advisorFilterLabel}
                allLabel={t.dashboard.allAdvisors}
                value={advisorId}
                advisors={advisors}
              />
            ) : null}
          </div>
        </div>

        {timelineError ? (
          <p className="alert" role="alert">{timelineError}</p>
        ) : timelineData ? (
          <ReportsTimeline points={timelineData.points} locale={lang(locale) as "fa" | "en"} />
        ) : null}
      </section>
    </main>
  );
}