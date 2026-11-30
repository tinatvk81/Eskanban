import { notFound, redirect } from "next/navigation";
import { CollectedCityFilter } from "@/components/CollectedCityFilter";
import { CollectedListingsTable } from "@/components/CollectedListingsTable";
import { Topbar } from "@/components/Topbar";
import { isLocale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { apiFetch } from "@/lib/api";
import type { CollectedListingPage } from "@/lib/collectedListingTypes";
import { getCurrentUser, getSessionToken } from "@/lib/session";

export const dynamic = "force-dynamic";

type SourceOption = {
  key: string;
  label_fa: string;
  label_en: string;
  status: string;
};

type VocabItem = {
  key: string;
  fa: string;
  en: string;
};

type VocabResponse = {
  deal_types: VocabItem[];
  property_types: VocabItem[];
};

function validDate(value: string | undefined): string {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return "";

  const parsed = new Date(`${value}T00:00:00Z`);
  if (
    Number.isNaN(parsed.getTime()) ||
    parsed.toISOString().slice(0, 10) !== value
  ) {
    return "";
  }

  return value;
}

function validPositiveInteger(value: string | undefined): number | null {
  if (!value || !/^[1-9]\d*$/.test(value)) return null;
  const parsed = Number(value);
  return Number.isSafeInteger(parsed) ? parsed : null;
}

export default async function CollectedListingsPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{
    source?: string;
    seller_type?: string;
    posted_after?: string;
    city_id?: string;
    deal_type?: string;
    property_type?: string;
    page?: string;
  }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();

  const query = await searchParams;
  const sellerTypes = ["private_person", "agency", "unknown"] as const;
  const sellerType = sellerTypes.includes(
    query.seller_type as (typeof sellerTypes)[number],
  )
    ? query.seller_type!
    : "";

  const postedAfter = validDate(query.posted_after);
  const cityId = validPositiveInteger(query.city_id);
  const parsedPage = validPositiveInteger(query.page);
  const page = parsedPage ?? 1;

  const t = getMessages(locale);
  const current = await getCurrentUser();

  if (current.status === "unauthenticated") {
    redirect(`/${locale}/login`);
  }

  if (current.status === "unavailable") {
    return (
      <main className="container">
        <Topbar locale={locale} t={t} path="/listings/collected" />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }

  if (current.data.user.must_change_password) {
    redirect(`/${locale}/change-password`);
  }

  const token = (await getSessionToken()) ?? undefined;

  const [sourcesResult, vocabResult] = await Promise.all([
    apiFetch<SourceOption[]>(
      "/api/v1/listings/collected/sources",
      { token },
    ),
    apiFetch<VocabResponse>(
      "/api/v1/reference/vocab",
      { token },
    ),
  ]);

  if (
    (!sourcesResult.ok && sourcesResult.status === 401) ||
    (!vocabResult.ok && vocabResult.status === 401)
  ) {
    redirect(`/${locale}/login`);
  }

  const sources = sourcesResult.ok ? sourcesResult.data : [];
  const vocab = vocabResult.ok ? vocabResult.data : {
    deal_types: [],
    property_types: [],
  };

  const source = sources.some((item) => item.key === query.source)
    ? query.source!
    : "";

  const dealType = vocab.deal_types.some(
    (item) => item.key === query.deal_type,
  )
    ? query.deal_type!
    : "";

  const propertyType = vocab.property_types.some(
    (item) => item.key === query.property_type,
  )
    ? query.property_type!
    : "";

  const paramsQuery = new URLSearchParams({
    page: String(page),
    page_size: "20",
  });

  if (source) paramsQuery.set("source", source);
  if (sellerType) paramsQuery.set("seller_type", sellerType);
  if (postedAfter) paramsQuery.set("posted_after", postedAfter);
  if (cityId !== null) paramsQuery.set("city_id", String(cityId));
  if (dealType) paramsQuery.set("deal_type", dealType);
  if (propertyType) paramsQuery.set("property_type", propertyType);

  const result = await apiFetch<CollectedListingPage>(
    `/api/v1/listings/collected?${paramsQuery.toString()}`,
    { token },
  );

  if (!result.ok && result.status === 401) {
    redirect(`/${locale}/login`);
  }

  const l = t.listings;
  const c = l.collected;
  const data = result.ok ? result.data : null;
  const isPersian = locale === "fa";

  function pageUrl(nextPage: number) {
    const q = new URLSearchParams();
    if (source) q.set("source", source);
    if (sellerType) q.set("seller_type", sellerType);
    if (postedAfter) q.set("posted_after", postedAfter);
    if (cityId !== null) q.set("city_id", String(cityId));
    if (dealType) q.set("deal_type", dealType);
    if (propertyType) q.set("property_type", propertyType);
    q.set("page", String(nextPage));
    return `/${locale}/listings/collected?${q.toString()}`;
  }

  return (
    <main className="container files-page">
      <Topbar locale={locale} t={t} path="/listings/collected" />
      <h1>{c.title}</h1>

      <p>
        <a className="files-link" href={`/${locale}/listings`}>
          {l.title}
        </a>
      </p>

      <form method="get" className="files-grid">
        <label className="files-field">
          <span>{c.filterLabel}</span>
          <select name="source" defaultValue={source}>
            <option value="">{c.allSources}</option>
            {sources.map((item) => (
              <option key={item.key} value={item.key}>
                {isPersian ? item.label_fa : item.label_en}
              </option>
            ))}
          </select>
        </label>

        <CollectedCityFilter
          initialCityId={cityId}
          label={c.cityLabel}
          placeholder={c.cityPlaceholder}
          searching={c.citySearching}
          noResults={c.cityNoResults}
          clearLabel={c.clearCity}
          selectedLabel={c.selectedCity}
        />

        <label className="files-field">
          <span>{c.dealTypeLabel}</span>
          <select name="deal_type" defaultValue={dealType}>
            <option value="">{c.allDealTypes}</option>
            {vocab.deal_types.map((item) => (
              <option key={item.key} value={item.key}>
                {isPersian ? item.fa : item.en}
              </option>
            ))}
          </select>
        </label>

        <label className="files-field">
          <span>{c.propertyTypeLabel}</span>
          <select name="property_type" defaultValue={propertyType}>
            <option value="">{c.allPropertyTypes}</option>
            {vocab.property_types.map((item) => (
              <option key={item.key} value={item.key}>
                {isPersian ? item.fa : item.en}
              </option>
            ))}
          </select>
        </label>

        <label className="files-field">
          <span>{c.sellerTypeLabel}</span>
          <select name="seller_type" defaultValue={sellerType}>
            <option value="">{c.allSellerTypes}</option>
            <option value="private_person">{c.privatePerson}</option>
            <option value="agency">{c.agency}</option>
            <option value="unknown">{c.unknownSeller}</option>
          </select>
        </label>

        <label className="files-field">
          <span>{c.postedAfterLabel}</span>
          <input
            type="date"
            name="posted_after"
            defaultValue={postedAfter}
          />
        </label>

        <div className="files-actions">
          <button type="submit" className="files-btn files-btn--primary">
            {c.applyFilter}
          </button>
          <a
            className="files-btn"
            href={`/${locale}/listings/collected`}
          >
            {c.clearFilters}
          </a>
        </div>
      </form>

      {data ? (
        data.items.length ? (
          <>
            <p className="files-count">
              {l.count.replace("{n}", String(data.total))}
            </p>
            <CollectedListingsTable
              rows={data.items}
              locale={locale}
              t={t}
            />
            {data.total_pages > 1 ? (
              <nav className="files-actions" aria-label={c.pagination}>
                {data.page > 1 ? (
                  <a className="files-btn" href={pageUrl(data.page - 1)}>
                    {c.previous}
                  </a>
                ) : null}
                <span className="files-muted">
                  {c.pageOf
                    .replace("{page}", String(data.page))
                    .replace("{total}", String(data.total_pages))}
                </span>
                {data.page < data.total_pages ? (
                  <a className="files-btn" href={pageUrl(data.page + 1)}>
                    {c.next}
                  </a>
                ) : null}
              </nav>
            ) : null}
          </>
        ) : (
          <p className="files-muted">{c.empty}</p>
        )
      ) : (
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      )}
    </main>
  );
}
