import { notFound, redirect } from "next/navigation";
import { CityAutocomplete } from "@/components/CityAutocomplete";
import { CollectedCatalogue } from "@/components/CollectedCatalogue";
import { Topbar } from "@/components/Topbar";
import "@/styles/ingestion.css";
import "@/styles/files.css";
import { isLocale, type Locale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { apiFetch } from "@/lib/api";
import type { CollectedListingPage } from "@/lib/collectedListingTypes";
import type { VocabMap } from "@/lib/propertyTypes";
import { getCurrentUser, getSessionToken } from "@/lib/session";

export const dynamic = "force-dynamic";

// Source order requested by the owner: Divar, Sheypoor, iHome, Kilid.
const SOURCE_TABS = ["divar", "sheypoor", "ihome", "kilid", "sesooot"] as const;
type SourceTab = (typeof SOURCE_TABS)[number];
const PAGE_SIZES = [8, 10, 20] as const;
const DEFAULT_PAGE_SIZE = 10;

type CityOption = {
  id: number;
  name: string;
  province_id: number;
  province_name: string;
};

export default async function CollectedListingsPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams?: Promise<{
    source?: string;
    q?: string;
    city?: string;
    district?: string;
    deal_type?: string;
    page?: string;
    page_size?: string;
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
        <Topbar locale={locale} t={t} path="/listings/collected" />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }
  if (current.data.user.must_change_password) redirect(`/${locale}/change-password`);

  const token = (await getSessionToken()) ?? undefined;
  const query = searchParams ? await searchParams : {};
  const l = t.listings;
  const c = l.collected;

  const selectedSource =
    query.source && (SOURCE_TABS as readonly string[]).includes(query.source)
      ? (query.source as SourceTab)
      : "";
  const searchQuery = query.q ? query.q.trim().slice(0, 120) : "";
  const district = query.district ? query.district.trim().slice(0, 100) : "";
  const cityId = query.city && /^[1-9]\d{0,9}$/.test(query.city) ? query.city : "514";
  const selectedDealType = query.deal_type && /^[a-z_]+$/.test(query.deal_type) ? query.deal_type : "";
  const page = query.page && /^[1-9]\d*$/.test(query.page) ? Number(query.page) : 1;
  const pageSize = query.page_size && (PAGE_SIZES as readonly number[]).includes(Number(query.page_size))
    ? Number(query.page_size)
    : DEFAULT_PAGE_SIZE;

  const [vocabResult, cityResult, listResult] = await Promise.all([
    apiFetch<VocabMap>("/api/v1/vocab", { token }),
    cityId
      ? apiFetch<CityOption>(`/api/v1/geo/cities/${cityId}`, { token })
      : Promise.resolve(null),
    (async () => {
      const listQuery = new URLSearchParams();
      listQuery.set("page", String(page));
      listQuery.set("page_size", String(pageSize));
      if (selectedSource) listQuery.set("source", selectedSource);
      if (searchQuery) listQuery.set("q", searchQuery);
      if (cityId) listQuery.set("city_id", cityId);
      if (district) listQuery.set("district", district);
      if (selectedDealType) listQuery.set("deal_type", selectedDealType);
      return apiFetch<CollectedListingPage>(
        `/api/v1/listings/collected?${listQuery.toString()}`,
        { token },
      );
    })(),
  ]);

  const initialCity = cityResult && cityResult.ok ? cityResult.data : null;
  if (!listResult.ok && listResult.status === 401) redirect(`/${locale}/login`);
  const vocab: VocabMap = vocabResult.ok ? vocabResult.data : {};
  const data = listResult.ok ? listResult.data : null;

  function paramsWith(changes: Record<string, string>): string {
    const q = new URLSearchParams();
    if (selectedSource) q.set("source", selectedSource);
    if (searchQuery) q.set("q", searchQuery);
    if (cityId) q.set("city", cityId);
    if (district) q.set("district", district);
    if (selectedDealType) q.set("deal_type", selectedDealType);
    if (pageSize !== DEFAULT_PAGE_SIZE) q.set("page_size", String(pageSize));
    for (const [key, value] of Object.entries(changes)) {
      if (value) q.set(key, value);
      else q.delete(key);
    }
    return `/${locale}/listings/collected?${q.toString()}`;
  }

  return (
    <main className="container files-page">
      <Topbar locale={locale} t={t} path="/listings/collected" user={current.data.user} />
      <div className="files-head">
        <h1>{c.title}</h1>
      </div>

      <form method="get" className="files-grid listings-filters" aria-label={c.filterLabel}>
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
          <span>{c.filterLabel}</span>
          <select name="source" defaultValue={selectedSource}>
            <option value="">{c.allSources}</option>
            {SOURCE_TABS.map((source) => (
              <option key={source} value={source}>{c.sources[source]}</option>
            ))}
          </select>
        </label>
        <CityAutocomplete
          initialCity={initialCity}
          initialDistrict={district}
          labels={{
            city: t.files.city,
            district: t.files.district,
            cityPlaceholder: t.files.cityPlaceholder,
            districtPlaceholder: t.files.districtPlaceholder,
            citySearching: t.files.citySearching,
            cityNoResults: t.files.cityNoResults,
            districtHint: t.files.districtHint,
          }}
        />
        <label className="files-field">
          <span>{c.dealTypeLabel}</span>
          <select name="deal_type" defaultValue={selectedDealType}>
            <option value="">{c.allDealTypes}</option>
            {(vocab.deal_types ?? []).map((i) => (
              <option key={i.key} value={i.key}>{i[locale]}</option>
            ))}
          </select>
        </label>
        <label className="files-field">
          <span>{c.pageSizeLabel}</span>
          <select name="page_size" defaultValue={String(pageSize)}>
            {PAGE_SIZES.map((size) => (
              <option key={size} value={String(size)}>{size}</option>
            ))}
          </select>
        </label>
        <div className="files-actions listings-filter-actions">
          <button type="submit" className="files-btn files-btn--primary">{c.applyFilter}</button>
          <a className="files-btn" href={`/${locale}/listings/collected`}>{c.clearFilters}</a>
        </div>
      </form>

      {listResult.ok ? (
        <>
          {data && data.items.length > 0 ? (
            <p className="files-count">{l.count.replace("{n}", String(data.total))}</p>
          ) : null}
          <CollectedCatalogue rows={data?.items ?? []} vocab={vocab} locale={locale} t={t} />
          {data && data.total_pages > 1 ? (
            <nav className="files-pager" aria-label={c.pagination}>
              {data.page > 1 ? (
                <a className="files-btn" href={paramsWith({ page: String(data.page - 1) })}>
                  {c.previous}
                </a>
              ) : null}
              <span className="files-muted">
                {c.pageOf.replace("{page}", String(data.page)).replace("{total}", String(data.total_pages))}
              </span>
              {data.page < data.total_pages ? (
                <a className="files-btn" href={paramsWith({ page: String(data.page + 1) })}>
                  {c.next}
                </a>
              ) : null}
            </nav>
          ) : null}
        </>
      ) : (
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      )}
    </main>
  );
}
