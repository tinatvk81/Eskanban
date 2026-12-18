import { notFound, redirect } from "next/navigation";
import { CollectedListingsFilters } from "@/components/CollectedListingsFilters";
import { CollectedListingsTable } from "@/components/CollectedListingsTable";
import { Topbar } from "@/components/Topbar";
import "@/styles/ingestion.css";
import "@/styles/files.css";
import { isLocale } from "@/i18n/config";
import { getMessages } from "@/i18n/getMessages";
import { apiFetch } from "@/lib/api";
import { SOURCES, type CollectedSource } from "@/lib/collectedSources";
import type { CollectedListingPage } from "@/lib/collectedListingTypes";
import type { VocabMap } from "@/lib/propertyTypes";
import { getCurrentUser, getSessionToken } from "@/lib/session";
import type { Locale } from "@/i18n/config";

export const dynamic = "force-dynamic";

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

export default async function CollectedSourcePage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string; source: string }>;
  searchParams?: Promise<{
    seller_type?: string;
    posted_after?: string;
    city_id?: string;
    deal_type?: string;
    property_type?: string;
    district?: string;
    page?: string;
  }>;
}) {
  const { locale: rawLocale, source: rawSource } = await params;
  if (!isLocale(rawLocale)) notFound();
  if (!SOURCES.includes(rawSource as CollectedSource)) notFound();
  const locale: Locale = rawLocale;
  const source = rawSource as CollectedSource;
  const t = getMessages(locale);

  const current = await getCurrentUser();
  if (current.status === "unauthenticated") redirect(`/${locale}/login`);
  if (current.status === "unavailable") {
    return (
      <main className="container">
        <Topbar locale={locale} t={t} path={`/listings/${source}`} />
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      </main>
    );
  }
  if (current.data.user.must_change_password) redirect(`/${locale}/change-password`);

  const token = (await getSessionToken()) ?? undefined;
  const query = searchParams ? await searchParams : {};

  const vocabResult = await apiFetch<VocabMap>("/api/v1/vocab", { token });
  const vocab: VocabMap = vocabResult.ok ? vocabResult.data : {};

  const l = t.listings;
  const c = l.collected;
  const basePath = `/${locale}/listings/${source}`;

  const sellerTypes = ["private_person", "agency", "unknown"] as const;
  const sellerType = sellerTypes.includes(query.seller_type as (typeof sellerTypes)[number])
    ? query.seller_type!
    : "";
  const postedAfter = validDate(query.posted_after);
  const cityId = validPositiveInteger(query.city_id);
  const parsedPage = validPositiveInteger(query.page);
  const page = parsedPage ?? 1;
  const dealTypeList = vocab.deal_types ?? [];
  const propertyTypeList = vocab.property_types ?? [];
  const dealType = dealTypeList.some((item) => item.key === query.deal_type) ? query.deal_type! : "";
  const propertyType = propertyTypeList.some((item) => item.key === query.property_type)
    ? query.property_type!
    : "";
  const district = query.district ?? "";

  const paramsQuery = new URLSearchParams({ page: String(page), page_size: "20", source });
  if (sellerType) paramsQuery.set("seller_type", sellerType);
  if (postedAfter) paramsQuery.set("posted_after", postedAfter);
  if (cityId !== null) paramsQuery.set("city_id", String(cityId));
  if (dealType) paramsQuery.set("deal_type", dealType);
  if (propertyType) paramsQuery.set("property_type", propertyType);
  if (district) paramsQuery.set("district", district);

  const result = await apiFetch<CollectedListingPage>(
    `/api/v1/listings/collected?${paramsQuery.toString()}`,
    { token },
  );
  if (!result.ok && result.status === 401) redirect(`/${locale}/login`);
  const data = result.ok ? result.data : null;

  function pageUrl(nextPage: number) {
    const q = new URLSearchParams();
    if (sellerType) q.set("seller_type", sellerType);
    if (postedAfter) q.set("posted_after", postedAfter);
    if (cityId !== null) q.set("city_id", String(cityId));
    if (dealType) q.set("deal_type", dealType);
    if (propertyType) q.set("property_type", propertyType);
    if (district) q.set("district", district);
    q.set("page", String(nextPage));
    return `${basePath}?${q.toString()}`;
  }

  return (
    <main className="container files-page">
            <Topbar locale={locale} t={t} path={`/listings/${source}`} user={current.data.user} />
            <h1>{c.sources[source]}</h1>
      <p className="files-muted">{c.title}</p>

      <CollectedListingsFilters
        locale={locale as "fa" | "en"}
        messages={c}
        vocab={vocab}
        basePath={basePath}
        source={source}
        sellerType={sellerType}
        postedAfter={postedAfter}
        cityId={cityId}
        dealType={dealType}
        propertyType={propertyType}
        district={district}
      />

      {data ? (
        data.items.length ? (
          <>
            <p className="files-count">{l.count.replace("{n}", String(data.total))}</p>
            <CollectedListingsTable rows={data.items} locale={locale as "fa" | "en"} t={t} />
            {data.total_pages > 1 ? (
              <nav className="files-actions" aria-label={c.pagination}>
                {data.page > 1 ? (
                  <a className="files-btn" href={pageUrl(data.page - 1)}>{c.previous}</a>
                ) : null}
                <span className="files-muted">
                  {c.pageOf.replace("{page}", String(data.page)).replace("{total}", String(data.total_pages))}
                </span>
                {data.page < data.total_pages ? (
                  <a className="files-btn" href={pageUrl(data.page + 1)}>{c.next}</a>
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
