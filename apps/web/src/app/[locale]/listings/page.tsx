import { notFound, redirect } from "next/navigation";
import { AddListingLinkForm } from "@/components/AddListingLinkForm";
import { ListingsTable } from "@/components/ListingsTable";
import { IngestionStatusPanel } from "@/components/IngestionStatusPanel";
import { Topbar } from "@/components/Topbar";
import "@/styles/ingestion.css";
import "@/styles/files.css";
import { isLocale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { apiFetch } from "@/lib/api";
import type { ListingPage, ListingUserOption } from "@/lib/listingTypes";
import type { IngestionStatusResponse } from "@/lib/ingestionTypes";
import type { VocabMap } from "@/lib/propertyTypes";
import { getCurrentUser, getSessionToken } from "@/lib/session";
import type { Locale } from "@/i18n/config";

export const dynamic = "force-dynamic";

export default async function ListingsPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams?: Promise<{
    status?: string;
    assigned_user_id?: string;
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
  const ingestionData = ingestionResult?.ok === true ? ingestionResult.data : null;

  const statuses = ["new", "dismissed", "converted"] as const;
  const selectedStatus = query.status && statuses.includes(query.status as (typeof statuses)[number])
    ? query.status
    : "new";
  const selectedAssignee = isManager && users.some((user) => user.id === query.assigned_user_id)
    ? query.assigned_user_id!
    : "";
  const listQuery = new URLSearchParams();
  if (selectedStatus) listQuery.set("status", selectedStatus);
  listQuery.set("page", "1");
  listQuery.set("page_size", "20");
  if (selectedAssignee) listQuery.set("assigned_user_id", selectedAssignee);
  const list = await apiFetch<ListingPage>(`/api/v1/listings?${listQuery.toString()}`, { token });
  if (!list.ok && list.status === 401) redirect(`/${locale}/login`);

  return (
    <main className="container files-page">
      <Topbar locale={locale} t={t} path="/listings" />
      <h1>{l.title}</h1>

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

      <AddListingLinkForm locale={locale} t={t} />

      <form method="get" className="files-grid" aria-label={l.listingFilters}>
        <label className="files-field">
          <span>{l.statusFilter}</span>
          <select name="status" defaultValue={selectedStatus}>
            <option value="new">{l.statusLabel.new}</option>
            <option value="dismissed">{l.statusLabel.dismissed}</option>
            <option value="converted">{l.statusLabel.converted}</option>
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
        <div className="files-actions"><button type="submit" className="files-btn">{l.applyListingFilters}</button></div>
      </form>

      {list.ok ? (
        list.data.items.length > 0 ? (
          <>
            <p className="files-count">{l.count.replace("{n}", String(list.data.total))}</p>
            <ListingsTable rows={list.data.items} vocab={vocab} locale={locale} t={t} users={users} isManager={isManager} />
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
