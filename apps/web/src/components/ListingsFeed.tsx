"use client";

import { useEffect, useState } from "react";
import type { CollectedListingPage, CollectedListingRow } from "@/lib/collectedListingTypes";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { formatToman } from "@/lib/format";

type Props = {
  locale: Locale;
  t: Messages;
  sources: readonly string[];
};

const FEED_PAGE_SIZES = [10, 20] as const;

function priceText(row: CollectedListingRow, locale: Locale, t: Messages): string {
  if (row.price_total) return formatToman(row.price_total, locale, t.files.units);
  if (row.monthly_rent) return formatToman(row.monthly_rent, locale, t.files.units);
  if (row.deposit) return formatToman(row.deposit, locale, t.files.units);
  return "—";
}

export function ListingsFeed({ locale, t, sources }: Props) {
  const c = t.listings.collected;
  const sourceLabels = c.sources as Record<string, string>;
  const [source, setSource] = useState("");
  const [pageSize, setPageSize] = useState<number>(10);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<CollectedListingPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(false);
    const q = new URLSearchParams();
    q.set("page", String(page));
    q.set("page_size", String(pageSize));
    if (source) q.set("source", source);
    fetch(`/api/listings/collected-feed?${q.toString()}`)
      .then((res) => {
        if (!res.ok) throw new Error("bad status");
        return res.json() as Promise<CollectedListingPage>;
      })
      .then((json) => {
        if (!cancelled) setData(json);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [source, pageSize, page]);

  return (
    <section className="ingestion-panel" aria-labelledby="listings-feed-title">
      <div className="files-head">
        <h2 id="listings-feed-title">{c.feedTitle}</h2>
        <div className="files-actions">
          <select
            className="files-field"
            value={source}
            onChange={(e) => {
              setPage(1);
              setSource(e.target.value);
            }}
          >
            <option value="">{c.allSources}</option>
            {sources.map((key) => (
              <option key={key} value={key}>{sourceLabels[key] ?? key}</option>
            ))}
          </select>
          <select
            className="files-field"
            value={String(pageSize)}
            onChange={(e) => {
              setPage(1);
              setPageSize(Number(e.target.value));
            }}
          >
            {FEED_PAGE_SIZES.map((size) => (
              <option key={size} value={size}>{size}</option>
            ))}
          </select>
        </div>
      </div>

      {error ? (
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      ) : loading ? (
        <p className="files-muted">…</p>
      ) : !data || data.items.length === 0 ? (
        <p className="files-muted">{c.empty}</p>
      ) : (
        <>
          <div className="listings-board">
            {data.items.map((row) => (
              <article key={row.id} className="listing-card">
                <div className="listing-card__head">
                  <span className="files-badge">{sourceLabels[row.source] ?? row.source}</span>
                  <a href={row.url} target="_blank" rel="noreferrer noopener" className="listing-card__title">
                    <strong>{row.title ?? "—"}</strong>
                  </a>
                </div>
                <div className="listing-card__meta">
                  {row.district ? <span>{`${t.listings.fields.district}: ${row.district}`}</span> : null}
                  {row.city_name ? <span>{row.city_name}</span> : null}
                  <span>{priceText(row, locale, t)}</span>
                  <a href={row.url} target="_blank" rel="noreferrer noopener" className="files-link">
                    {t.listings.viewOriginal}
                  </a>
                </div>
              </article>
            ))}
          </div>
          {data.total_pages > 1 ? (
            <nav className="files-pager" aria-label={c.pagination}>
              {data.page > 1 ? (
                <button type="button" className="files-btn" onClick={() => setPage((p) => p - 1)}>
                  {c.previous}
                </button>
              ) : null}
              <span className="files-muted">
                {c.pageOf.replace("{page}", String(data.page)).replace("{total}", String(data.total_pages))}
              </span>
              {data.page < data.total_pages ? (
                <button type="button" className="files-btn" onClick={() => setPage((p) => p + 1)}>
                  {c.next}
                </button>
              ) : null}
            </nav>
          ) : null}
        </>
      )}
    </section>
  );
}