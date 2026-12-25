import { notFound, redirect } from "next/navigation";
import { AddListingLinkForm } from "@/components/AddListingLinkForm";
import { ListingsTable } from "@/components/ListingsTable";
import { RefreshButton } from "@/components/RefreshButton";
import { IngestionStatusPanel } from "@/components/IngestionStatusPanel";
import { Topbar } from "@/components/Topbar";
import "@/styles/ingestion.css";
import "@/styles/files.css";
import { isLocale, type Locale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { apiFetch } from "@/lib/api";
import type { ListingPage, ListingUserOption } from "@/lib/listingTypes";
import type { IngestionStatusResponse } from "@/lib/ingestionTypes";
import type { VocabMap } from "@/lib/propertyTypes";
import { getCurrentUser, getSessionToken } from "@/lib/session";
import { ListingsFeed } from "@/components/ListingsFeed";

export const dynamic = "force-dynamic";

// Source order requested by the owner: Divar, Sheypoor, iHome, Kilid.
const SOURCE_TABS = ["divar", "sheypoor", "ihome", "kilid", "sesooot"] as const;
type SourceTab = (typeof SOURCE_TABS)[number];
const PAGE_SIZE = 20;

export default async function ListingsPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams?: Promise<{
    status?: string;
    assigned_user_id?: string;
    source?: string;
    q?: string;
    page?: string;
  }>;
}) {
  const { locale: rawLocale } = await params;
  if (!isLocale(rawLocale)) notFound();
  const locale: Locale = rawLocale;
  const t = getMessages(locale);

  const current = await getCurrentUser();
  if (current.status === "unauthenticated") redirect(`/${locale}/login`);
  if (current.status === "unavailable") {
    return (
      <main className="container">
        <Topbar locale={locale} t={t} path="/listings" />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }
  if (current.data.user.must_change_password) redirect(`/${locale}/change-password`);

  const token = (await getSessionToken()) ?? undefined;
  const isManager = current.data.user.role === "manager";
  const query = searchParams ? await searchParams : {};

  const [usersResult, vocabResult, ingestionResult] = await Promise.all([
    isManager ? apiFetch<ListingUserOption[]>("/api/v1/users", { token }) : Promise.resolve(null),
    apiFetch<VocabMap>("/api/v1/vocab", { token }),
    isManager
      ? apiFetch<IngestionStatusResponse>("/api/v1/ingestion/status", { token })
      : Promise.resolve(null),
  ]);
  if (usersResult && !usersResult.ok && usersResult.status === 401) redirect(`/${locale}/login`);
  const users = usersResult?.ok ? usersResult.data.filter((user) => user.is_active) : [];
  if (ingestionResult && !ingestionResult.ok && ingestionResult.status === 401) {
    redirect(`/${locale}/login`);
  }
  const vocab: VocabMap = vocabResult.ok ? vocabResult.data : {};
  const l = t.listings;
  const c = l.collected;
  const ingestionData = ingestionResult?.ok === true ? ingestionResult.data : null;

  // "all" is a UI-only value: the API receives no status filter in that case.
  const statuses = ["new", "dismissed", "converted", "all"] as const;
  const selectedStatus = query.status && statuses.includes(query.status as (typeof statuses)[number])
    ? query.status
    : "new";
  const selectedAssignee = isManager && users.some((user) => user.id === query.assigned_user_id)
    ? query.assigned_user_id!
    : "";
  const selectedSource = query.source && (SOURCE_TABS as readonly string[]).includes(query.source)
    ? (query.source as SourceTab)
    : "";
  const searchQuery = query.q ? query.q.trim().slice(0, 120) : "";
  const page = query.page && /^[1-9]\d*$/.test(query.page) ? Number(query.page) : 1;

  const listQuery = new URLSearchParams();
  if (selectedStatus !== "all") listQuery.set("status", selectedStatus);
  listQuery.set("page", String(page));
  listQuery.set("page_size", String(PAGE_SIZE));
  if (selectedAssignee) listQuery.set("assigned_user_id", selectedAssignee);
  if (selectedSource) listQuery.set("source", selectedSource);
  if (searchQuery) listQuery.set("q", searchQuery);
  const list = await apiFetch<ListingPage>(`/api/v1/listings?${listQuery.toString()}`, { token });
  if (!list.ok && list.status === 401) redirect(`/${locale}/login`);

  function paramsWith(changes: Record<string, string>): string {
    const q = new URLSearchParams();
    if (selectedStatus && selectedStatus !== "all") q.set("status", selectedStatus);
    if (selectedAssignee) q.set("assigned_user_id", selectedAssignee);
    if (selectedSource) q.set("source", selectedSource);
    if (searchQuery) q.set("q", searchQuery);
    for (const [key, value] of Object.entries(changes)) {
      if (value) q.set(key, value);
      else q.delete(key);
    }
    return `/${locale}/listings?${q.toString()}`;
  }

  const data = list.ok ? list.data : null;

  return (
    <main className="container files-page">
      <Topbar locale={locale} t={t} path="/listings" user={current.data.user} />
      <div className="files-head">
        <h1>{l.title}</h1>
        <div className="files-actions">
          <RefreshButton t={t} />
          <AddListingLinkForm locale={locale} t={t} />
        </div>
      </div>

      <form method="get" className="files-grid listings-filters" aria-label={l.listingFilters}>
        <label className="files-field files-field--wide">
          <span>{l.searchLabel}</span>
          <input
            type="search"
            name="q"
            maxLength={120}
            defaultValue={searchQuery}
            placeholder={l.searchPlaceholder}
          />
        </label>
        <label className="files-field">
          <span>{l.statusFilter}</span>
          <select name="status" defaultValue={selectedStatus}>
            <option value="new">{l.statusLabel.new}</option>
            <option value="dismissed">{l.statusLabel.dismissed}</option>
            <option value="converted">{l.statusLabel.converted}</option>
            <option value="all">{l.allStatuses}</option>
          </select>
        </label>
        <label className="files-field">
          <span>{l.sourceFilter}</span>
          <select name="source" defaultValue={selectedSource}>
            <option value="">{c.allSources}</option>
            {SOURCE_TABS.map((source) => (
              <option key={source} value={source}>{c.sources[source]}</option>
            ))}
          </select>
        </label>
        {isManager ? (
          <label className="files-field">
            <span>{l.assignedFilter}</span>
            <select name="assigned_user_id" defaultValue={selectedAssignee}>
              <option value="">{l.allAssignees}</option>
              {users.map((user) => <option key={user.id} value={user.id}>{user.full_name}</option>)}
            </select>
          </label>
        ) : null}
        <div className="files-actions listings-filter-actions">
          <button type="submit" className="files-btn files-btn--primary">{l.applyListingFilters}</button>
          <a className="files-btn" href={`/${locale}/listings`}>{c.clearFilters}</a>
        </div>
      </form>

      {isManager ? (
        <IngestionStatusPanel
          locale={locale}
          messages={l.ingestion}
          data={ingestionData}
          error={
            ingestionResult && !ingestionResult.ok
              ? l.ingestion.unavailable
              : null
          }
        />
      ) : null}
      <ListingsFeed locale={locale} t={t} source={selectedSource} vocab={vocab} />
      {list.ok ? (
        list.data.items.length > 0 ? (
          <>
            <p className="files-count">{l.count.replace("{n}", String(list.data.total))}</p>
            <ListingsTable rows={list.data.items} vocab={vocab} locale={locale} t={t} users={users} isManager={isManager} />
            {data && data.total_pages > 1 ? (
              <nav className="files-pager" aria-label={c.pagination}>
                {data.page > 1 ? (
                  <a className="files-btn" href={paramsWith({ page: String(data.page - 1) })}>{c.previous}</a>
                ) : null}
                <span className="files-muted">
                  {c.pageOf.replace("{page}", String(data.page)).replace("{total}", String(data.total_pages))}
                </span>
                {data.page < data.total_pages ? (
                  <a className="files-btn" href={paramsWith({ page: String(data.page + 1) })}>{c.next}</a>
                ) : null}
              </nav>
            ) : null}
          </>
        ) : (
          <p className="files-muted">{l.empty}</p>
        )
      ) : (
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      )}
    </main>
  );
}
