"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CityPicker } from "@/components/CityPicker";
import type { CollectedListingPage, CollectedListingRow } from "@/lib/collectedListingTypes";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";
import { formatToman } from "@/lib/format";
import type { VocabMap } from "@/lib/propertyTypes";

type Props = {
  locale: Locale;
  t: Messages;
  source: string;
  vocab: VocabMap;
};

type ViewMode = "card" | "list";
type CallResult = { ok: true } | { ok: false; status: number; code?: string };

const FEED_PAGE_SIZES = [10, 20, 30, 50] as const;
const DEFAULT_FEED_PAGE_SIZE = 20;

async function call(listingId: string, action: string, body?: unknown): Promise<CallResult> {
  try {
    const res = await fetch(`/api/listings/collected/${listingId}/${action}`, {
      method: "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (res.ok) return { ok: true };
    let code: string | undefined;
    try {
      code = ((await res.json()) as { error?: { code?: string } })?.error?.code;
    } catch {
      /* non-JSON error body */
    }
    return { ok: false, status: res.status, code };
  } catch {
    return { ok: false, status: 503, code: "unavailable" };
  }
}

function priceText(row: CollectedListingRow, locale: Locale, t: Messages): string {
  if (row.price_total) return formatToman(row.price_total, locale, t.files.units);
  if (row.monthly_rent) return formatToman(row.monthly_rent, locale, t.files.units);
  if (row.deposit) return formatToman(row.deposit, locale, t.files.units);
  return "—";
}

function sellerBadge(row: CollectedListingRow, t: Messages): string | null {
  const c = t.listings.collected;
  if (row.seller_type === "agency") return c.agency;
  if (row.seller_type === "private_person") return c.privatePerson;
  return null;
}

function descriptionText(row: CollectedListingRow, locale: Locale, t: Messages): string {
  const vocab = t.listings.collected;
  const parts: string[] = [];
  if (row.property_types && row.property_types.length > 0) {
    parts.push(row.property_types.join("، "));
  }
  if (row.rooms) parts.push(`${row.rooms} ${locale === "fa" ? "خواب" : "rooms"}`);
  if (row.build_year) parts.push(String(row.build_year));
  return parts.length > 0 ? parts.join(" · ") : vocab.unknownSeller;
}

function QuickAddToProperty({
  row, locale, t, vocab, busy, onSubmit,
}: {
  row: CollectedListingRow;
  locale: Locale;
  t: Messages;
  vocab: VocabMap;
  busy: boolean;
  onSubmit: (values: { city_id: number | null; deal_type: string }) => void;
}) {
  const l = t.listings;
  const [dealType, setDealType] = useState(row.deal_type ?? "");
  const [cityId, setCityId] = useState<number | null>(row.city_id ?? null);

  return (
    <form
      className="files-grid listing-card__inline"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({ city_id: cityId, deal_type: dealType });
      }}
    >
      <label className="files-field">
        <span>{l.dealTypeLabel}</span>
        <select value={dealType} onChange={(e) => setDealType(e.target.value)}>
          <option value="">{l.choose}</option>
          {(vocab.deal_types ?? []).map((i) => <option key={i.key} value={i.key}>{i[locale]}</option>)}
        </select>
      </label>
      <CityPicker
        idPrefix={`feed-${row.id}`}
        initialCityId={row.city_id ?? null}
        value={cityId}
        onChange={setCityId}
        label={l.cityIdLabel}
        placeholder={l.cityIdPlaceholder}
        searching={l.citySearching}
        noResults={l.cityNoResults}
        cityCodeLabel={l.cityCodeLabel}
        selectedCityIdLabel={l.selectedCityIdLabel}
      />
      <div className="files-actions">
        <button type="submit" className="files-btn files-btn--primary" disabled={busy}>
          {busy ? l.collected.addingToProperty : l.collected.addToProperty}
        </button>
      </div>
    </form>
  );
}

export function ListingsFeed({ locale, t, source, vocab }: Props) {
  const c = t.listings.collected;
  const sourceLabels = c.sources as Record<string, string>;
  const router = useRouter();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(DEFAULT_FEED_PAGE_SIZE);
  const [data, setData] = useState<CollectedListingPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [viewMode, setViewMode] = useState<ViewMode>("card");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [addFormId, setAddFormId] = useState<string | null>(null);
  const [noteOpenId, setNoteOpenId] = useState<string | null>(null);
  const [noteDraft, setNoteDraft] = useState("");
  const [noteSaving, setNoteSaving] = useState(false);

  useEffect(() => {
    setPage(1);
  }, [source, pageSize]);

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
  }, [source, page, pageSize]);

  function patchRow(id: string, changes: Partial<CollectedListingRow>) {
    setData((old) =>
      old
        ? { ...old, items: old.items.map((row) => (row.id === id ? { ...row, ...changes } : row)) }
        : old,
    );
  }

  async function handleFailure(status: number, code?: string): Promise<string | undefined> {
    if (status === 401) {
      router.replace(`/${locale}/login`);
      return undefined;
    }
    return errorText(t, code);
  }

  async function togglePin(row: CollectedListingRow) {
    setBusyId(row.id);
    setActionError(null);
    const result = await call(row.id, row.is_pinned ? "unpin" : "pin");
    setBusyId(null);
    if (result.ok) {
      patchRow(row.id, { is_pinned: !row.is_pinned });
      return;
    }
    const message = await handleFailure(result.status, result.code);
    if (message) setActionError(message);
  }

  async function hide(row: CollectedListingRow) {
    if (!window.confirm(c.confirmHide)) return;
    setBusyId(row.id);
    setActionError(null);
    const result = await call(row.id, "hide");
    setBusyId(null);
    if (result.ok) {
      setData((old) => (old ? { ...old, items: old.items.filter((item) => item.id !== row.id) } : old));
      return;
    }
    const message = await handleFailure(result.status, result.code);
    if (message) setActionError(message);
  }

  function openNote(row: CollectedListingRow) {
    if (noteOpenId === row.id) {
      setNoteOpenId(null);
      return;
    }
    setNoteOpenId(row.id);
    setNoteDraft(row.note ?? "");
  }

  async function saveNote(row: CollectedListingRow) {
    setNoteSaving(true);
    try {
      const res = await fetch(`/api/listings/collected/${row.id}/note`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: noteDraft }),
      });
      if (res.ok) {
        const payload = (await res.json()) as { text: string | null };
        patchRow(row.id, { note: payload.text });
        setNoteOpenId(null);
        return;
      }
      if (res.status === 401) {
        router.replace(`/${locale}/login`);
      }
    } finally {
      setNoteSaving(false);
    }
  }

  async function addToProperty(row: CollectedListingRow, values?: { city_id: number | null; deal_type: string }) {
    setBusyId(row.id);
    setActionError(null);
    const body =
      values && (values.city_id !== null || values.deal_type)
        ? {
            ...(values.city_id !== null ? { city_id: values.city_id } : {}),
            ...(values.deal_type ? { deal_type: values.deal_type } : {}),
          }
        : undefined;
    const result = await call(row.id, "add-to-property", body);
    setBusyId(null);
    if (result.ok) {
      setAddFormId(null);
      patchRow(row.id, { already_added: true });
      router.refresh();
      return;
    }
    if (result.status === 409 || result.code === "listing_already_added") {
      setAddFormId(null);
      patchRow(row.id, { already_added: true });
      return;
    }
    if (result.code === "missing_property_values") {
      setAddFormId(row.id);
      setActionError(c.missingValues);
      return;
    }
    const message = await handleFailure(result.status, result.code);
    if (message) setActionError(message);
  }

  return (
    <section className="ingestion-panel" aria-labelledby="listings-feed-title">
      <div className="files-head">
        <h2 id="listings-feed-title">{c.feedTitle}</h2>
        <div className="files-actions">
          <button
            type="button"
            className={viewMode === "card" ? "files-btn files-btn--primary" : "files-btn"}
            onClick={() => setViewMode("card")}
          >
            {locale === "fa" ? "نمایش کارتی" : "Card view"}
          </button>
          <button
            type="button"
            className={viewMode === "list" ? "files-btn files-btn--primary" : "files-btn"}
            onClick={() => setViewMode("list")}
          >
            {locale === "fa" ? "نمایش لیستی" : "List view"}
          </button>
          <label className="files-field">
            <span>{locale === "fa" ? "تعداد در صفحه" : "Per page"}</span>
            <select value={pageSize} onChange={(e) => setPageSize(Number(e.target.value))}>
              {FEED_PAGE_SIZES.map((size) => (
                <option key={size} value={size}>{size}</option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {actionError ? <p className="alert" role="alert">{actionError}</p> : null}

      {error ? (
        <p className="alert" role="alert">{t.errors.unavailable}</p>
      ) : loading ? (
        <p className="files-muted">…</p>
      ) : !data || data.items.length === 0 ? (
        <p className="files-muted">{c.empty}</p>
      ) : (
        <>
          <div className={viewMode === "card" ? "feed-cards" : "listings-board"}>
            {data.items.map((row) => {
              const badge = sellerBadge(row, t);
              return (
                <article key={row.id} className={viewMode === "card" ? "feed-card" : "listing-card"}>
                  <div className="listing-card__head">
                    <span className="files-badge">{sourceLabels[row.source] ?? row.source}</span>
                    {badge ? <span className="files-badge files-badge--muted">{badge}</span> : null}
                    <a href={row.url} target="_blank" rel="noreferrer noopener" className="listing-card__title">
                      <strong>{row.title ?? "—"}</strong>
                    </a>
                  </div>

                  <p className="feed-card__meta-line">
                    {row.city_name ?? "—"}
                    {row.district ? ` · ${row.district}` : ""}
                  </p>
                  <p className="feed-card__meta-line">{priceText(row, locale, t)}</p>
                  {row.built_area_m2 ? (
                    <p className="feed-card__meta-line">{`${row.built_area_m2} m²`}</p>
                  ) : null}

                  {viewMode === "card" ? (
                    <p className="feed-card__description">{descriptionText(row, locale, t)}</p>
                  ) : null}

                  {row.owner_name || row.owner_phone ? (
                    <p className="feed-card__owner">
                      {row.owner_name ? row.owner_name : null}
                      {row.owner_name && row.owner_phone ? " · " : null}
                      {row.owner_phone ? (
                        <span
                          className="feed-card__owner-phone"
                          role="button"
                          tabIndex={0}
                          title={locale === "fa" ? "برای کپی کلیک کنید" : "Click to copy"}
                          onClick={() => void navigator.clipboard?.writeText(row.owner_phone ?? "")}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              void navigator.clipboard?.writeText(row.owner_phone ?? "");
                            }
                          }}
                        >
                          {`${locale === "fa" ? "شماره همراه" : "Phone"}: ${row.owner_phone}`}
                        </span>
                      ) : null}
                    </p>
                  ) : null}

                  <div className={viewMode === "card" ? "feed-card__actions" : "listing-card__actions"}>
                    <a href={row.url} target="_blank" rel="noreferrer noopener" className="files-btn">
                      {t.listings.viewOriginal}
                    </a>
                    <button
                      type="button"
                      className={row.is_pinned ? "files-btn files-btn--primary" : "files-btn"}
                      disabled={busyId === row.id}
                      aria-pressed={row.is_pinned}
                      onClick={() => void togglePin(row)}
                    >
                      {busyId === row.id ? (row.is_pinned ? c.unpinning : c.pinning) : row.is_pinned ? c.unpin : c.pin}
                    </button>
                    <button
                      type="button"
                      className="files-btn"
                      disabled={busyId === row.id}
                      onClick={() => void hide(row)}
                    >
                      {busyId === row.id ? c.hiding : c.hideButton}
                    </button>
                    {row.already_added ? (
                      row.property_id ? (
                        <a className="files-link" href={`/${locale}/files/${row.property_id}`}>
                          {c.viewFile}
                        </a>
                      ) : null
                    ) : (
                      <button
                        type="button"
                        className="files-btn files-btn--primary"
                        disabled={busyId === row.id}
                        onClick={() => {
                          if (row.city_id !== null && row.deal_type) {
                            void addToProperty(row);
                          } else {
                            setAddFormId(addFormId === row.id ? null : row.id);
                            setActionError(c.missingValues);
                          }
                        }}
                      >
                        {busyId === row.id ? c.addingToProperty : c.addToProperty}
                      </button>
                    )}
                    <button
                      type="button"
                      className={row.note ? "files-btn files-btn--primary" : "files-btn"}
                      onClick={() => openNote(row)}
                    >
                      {locale === "fa" ? "یادداشت" : "Note"}
                    </button>
                  </div>

                  {noteOpenId === row.id ? (
                    <div className="feed-card__note">
                      <textarea
                        maxLength={1000}
                        rows={3}
                        value={noteDraft}
                        onChange={(e) => setNoteDraft(e.target.value)}
                        placeholder={locale === "fa" ? "یادداشت شخصی شما..." : "Your private note..."}
                      />
                      <div className="files-actions">
                        <button
                          type="button"
                          className="files-btn files-btn--primary"
                          disabled={noteSaving}
                          onClick={() => void saveNote(row)}
                        >
                          {noteSaving ? "..." : locale === "fa" ? "ذخیره" : "Save"}
                        </button>
                        <button type="button" className="files-btn" onClick={() => setNoteOpenId(null)}>
                          {locale === "fa" ? "انصراف" : "Cancel"}
                        </button>
                      </div>
                    </div>
                  ) : null}

                  {addFormId === row.id && !row.already_added ? (
                    <QuickAddToProperty
                      row={row}
                      locale={locale}
                      t={t}
                      vocab={vocab}
                      busy={busyId === row.id}
                      onSubmit={(values) => void addToProperty(row, values)}
                    />
                  ) : null}
                </article>
              );
            })}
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
