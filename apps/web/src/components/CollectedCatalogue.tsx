"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { CityPicker } from "@/components/CityPicker";
import type { CollectedListingRow } from "@/lib/collectedListingTypes";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";
import { formatToman } from "@/lib/format";
import { detailGroups } from "@/lib/listingDetail";
import type { VocabMap } from "@/lib/propertyTypes";

type Props = {
  rows: CollectedListingRow[];
  vocab: VocabMap;
  locale: Locale;
  t: Messages;
};

type CallResult = { ok: true } | { ok: false; status: number; code?: string };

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

function sourceLabel(row: CollectedListingRow, t: Messages): string {
  const sources = t.listings.collected.sources as Record<string, string>;
  return sources[row.source] ?? row.source;
}

function priceText(row: CollectedListingRow, locale: Locale, t: Messages): string {
  if (row.price_total) return formatToman(row.price_total, locale, t.files.units);
  if (row.monthly_rent) return formatToman(row.monthly_rent, locale, t.files.units);
  if (row.deposit) return formatToman(row.deposit, locale, t.files.units);
  return "—";
}

function AddToPropertyForm({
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
        idPrefix={`collected-${row.id}`}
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

export function CollectedCatalogue({ rows: initialRows, vocab, locale, t }: Props) {
  const l = t.listings;
  const c = l.collected;
  const router = useRouter();
  const [rows, setRows] = useState(initialRows);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [openDetail, setOpenDetail] = useState<string | null>(null);
  const [addFormId, setAddFormId] = useState<string | null>(null);

  function patchRow(id: string, changes: Partial<CollectedListingRow>) {
    setRows((old) => old.map((row) => (row.id === id ? { ...row, ...changes } : row)));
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
      // Personal hide: remove only this user's card, no page reload needed.
      setRows((old) => old.filter((item) => item.id !== row.id));
      return;
    }
    const message = await handleFailure(result.status, result.code);
    if (message) setActionError(message);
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
      // Another request (e.g. a second tab) added it first: show the same state.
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
    <div className="listings-board">
      {actionError ? <p className="alert" role="alert">{actionError}</p> : null}
      {rows.length === 0 ? (
        <p className="files-muted" data-testid="collected-empty">{c.empty}</p>
      ) : null}
      {rows.map((row) => {
        const builtArea =
          row.built_area_m2 === null || row.built_area_m2 === "" ? null : String(row.built_area_m2);
        return (
          <article
            key={row.id}
            className={`listing-card${row.is_gone ? " listing-card--inactive" : ""}`}
            data-testid="collected-card"
          >
            <div className="listing-card__head">
              <button
                type="button"
                className="listing-card__title"
                aria-expanded={openDetail === row.id}
                onClick={() => setOpenDetail(openDetail === row.id ? null : row.id)}
              >
                <span className="files-badge">{sourceLabel(row, t)}</span>
                <strong>{row.title ?? "—"}</strong>
              </button>
              {row.is_pinned ? <span aria-hidden="true">📌</span> : null}
            </div>

            <div className="listing-card__meta">
              {row.district ? <span>{`${l.fields.district}: ${row.district}`}</span> : null}
              {row.city_name ? <span>{row.city_name}</span> : null}
              {builtArea ? <span>{`${l.fields.builtArea}: ${builtArea} m²`}</span> : null}
              <span>{priceText(row, locale, t)}</span>
              <a href={row.url} target="_blank" rel="noreferrer noopener" className="files-link">
                {l.viewOriginal}
              </a>
            </div>

            <div className="listing-card__actions">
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
                className="files-btn"
                aria-expanded={openDetail === row.id}
                onClick={() => setOpenDetail(openDetail === row.id ? null : row.id)}
              >
                {openDetail === row.id ? l.hideDetails : l.showDetails}
              </button>
            </div>

            {row.already_added ? (
              <p className="files-muted" data-testid="already-added">{c.addedToFiles}</p>
            ) : null}

            {addFormId === row.id && !row.already_added ? (
              <AddToPropertyForm
                row={row}
                locale={locale}
                t={t}
                vocab={vocab}
                busy={busyId === row.id}
                onSubmit={(values) => void addToProperty(row, values)}
              />
            ) : null}

            {openDetail === row.id ? (
              <div className="listing-detail">
                {detailGroups(row, vocab, locale, t).map((group) => (
                  <section key={group.title} className="listing-detail__group">
                    <h3>{group.title}</h3>
                    <dl className="listing-detail__list">
                      {group.rows.map(([label, value]) => (
                        <div key={label} className="listing-detail__row">
                          <dt>{label}</dt>
                          <dd>{value}</dd>
                        </div>
                      ))}
                    </dl>
                  </section>
                ))}
                <div className="files-actions">
                  <a href={row.url} target="_blank" rel="noreferrer noopener" className="files-link">
                    {l.viewOriginal}
                  </a>
                </div>
              </div>
            ) : null}
          </article>
        );
      })}
    </div>
  );
}
