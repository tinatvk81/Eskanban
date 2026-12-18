"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { CityPicker } from "@/components/CityPicker";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";
import { formatToman, labelOf } from "@/lib/format";
import type { ListingRow, ListingUserOption } from "@/lib/listingTypes";
import type { VocabMap } from "@/lib/propertyTypes";

type Props = {
  rows: ListingRow[];
  vocab: VocabMap;
  locale: Locale;
  t: Messages;
  users?: ListingUserOption[];
  isManager?: boolean;
};
type ListingEvent = {
  id: string;
  event_type: "rejected" | "assigned";
  reason: string | null;
  actor: { id: string; full_name: string };
  previous_assignee: { id: string; full_name: string } | null;
  assignee: { id: string; full_name: string } | null;
  created_at: string;
};

async function call(listingId: string, action: string, body?: unknown) {
  try {
    const res = await fetch(`/api/listings/${listingId}/${action}`, {
      method: "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (res.ok) return { ok: true as const };
    let code: string | undefined;
    try {
      code = ((await res.json()) as { error?: { code?: string } })?.error?.code;
    } catch {
      /* non-JSON error body */
    }
    return { ok: false as const, status: res.status, code };
  } catch {
    return { ok: false as const, status: 503, code: "unavailable" };
  }
}

function ConvertRow({
  row, locale, t, vocab, onDone,
}: {
  row: ListingRow; locale: Locale; t: Messages; vocab: VocabMap; onDone: () => void;
}) {
  const l = t.listings;
  const router = useRouter();
  const [dealType, setDealType] = useState(row.deal_type ?? "");
  const [cityId, setCityId] = useState<number | null>(row.city_id ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!dealType || cityId === null || !Number.isSafeInteger(cityId) || cityId <= 0) {
      setError(l.convertMissing);
      return;
    }
    setBusy(true);
    setError(null);
    const result = await call(row.id, "convert", { deal_type: dealType, city_id: cityId });
    setBusy(false);
    if (result.ok) { onDone(); router.refresh(); return; }
    if (result.status === 401) { router.replace(`/${locale}/login`); return; }
    setError(errorText(t, result.code));
  }

  return (
    <form onSubmit={submit} className="files-grid listing-card__inline">
      <label className="files-field">
        <span>{l.dealTypeLabel}</span>
        <select value={dealType} onChange={(e) => setDealType(e.target.value)}>
          <option value="">{l.choose}</option>
          {(vocab.deal_types ?? []).map((i) => <option key={i.key} value={i.key}>{i[locale]}</option>)}
        </select>
      </label>
      <CityPicker
        initialCityId={row.city_id ?? null} value={cityId} onChange={setCityId}
        label={l.cityIdLabel} placeholder={l.cityIdPlaceholder}
        searching={l.citySearching} noResults={l.cityNoResults}
        cityCodeLabel={l.cityCodeLabel} selectedCityIdLabel={l.selectedCityIdLabel}
      />
      <div className="files-actions">
        <button type="submit" className="files-btn files-btn--primary" disabled={busy}>
          {busy ? l.converting : l.convertConfirm}
        </button>
        {error ? <span role="alert">{error}</span> : null}
      </div>
    </form>
  );
}

type DetailGroup = { title: string; rows: Array<[string, string]> };

function detailGroups(
  row: ListingRow,
  vocab: VocabMap,
  locale: Locale,
  t: Messages,
): DetailGroup[] {
  const l = t.listings;
  const f = l.fields;
  const c = l.collected;
  const dash = "—";
  const boolText = (value: boolean | null | undefined) =>
    value === null || value === undefined ? dash : value ? l.yes : l.no;
  const dateText = (value: string | null) => {
    if (!value) return dash;
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? value
      : parsed.toLocaleDateString(locale === "fa" ? "fa-IR" : "en-GB");
  };
  const dateTimeText = (value: string | null) => {
    if (!value) return dash;
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? value
      : parsed.toLocaleString(locale === "fa" ? "fa-IR" : "en-GB");
  };
  const typesText = (keys: string[] | undefined, group?: VocabMap[string]) =>
    keys && keys.length ? keys.map((key) => labelOf(group, key, locale)).join("، ") : dash;
  const listText = (items: string[] | undefined) =>
    items && items.length ? items.join("، ") : dash;
  const sellerText =
    row.seller_type === "private_person" ? c.privatePerson
      : row.seller_type === "agency" ? c.agency
        : row.seller_type === "unknown" ? c.unknownSeller
          : dash;
  const numberText = (value: number | string | null) =>
    value === null || value === "" ? dash : String(value);

  return [
    {
      title: f.general,
      rows: [
        [f.dealType, row.deal_type ? labelOf(vocab.deal_types, row.deal_type, locale) : dash],
        [f.propertyTypes, typesText(row.property_types, vocab.property_types)],
        [f.postedAt, dateTimeText(row.posted_at)],
        [f.sellerType, sellerText],
      ],
    },
    {
      title: f.specs,
      rows: [
        [f.landArea, numberText(row.land_area_m2)],
        [f.builtArea, numberText(row.built_area_m2)],
        [f.rooms, row.rooms === null ? dash : String(row.rooms)],
        [f.floor, row.floor === null ? dash : String(row.floor)],
        [f.totalFloors, row.total_floors === null ? dash : String(row.total_floors)],
        [f.totalUnits, row.total_units === null ? dash : String(row.total_units)],
        [f.buildYear, row.build_year === null ? dash : String(row.build_year)],
        [f.direction, row.direction ?? dash],
        [f.isCorner, boolText(row.is_corner)],
      ],
    },
    {
      title: f.ownership,
      rows: [
        [f.documentType, row.document_type ? labelOf(vocab.document_types, row.document_type, locale) : dash],
        [f.documentNote, row.document_note ?? dash],
        [f.ownershipDang, row.ownership_dang === null ? dash : String(row.ownership_dang)],
        [f.isDivided, boolText(row.is_divided)],
        [f.deedScope, row.deed_scope ? labelOf(vocab.deed_scopes, row.deed_scope, locale) : dash],
        [f.ownershipKind, row.ownership_kind ? labelOf(vocab.ownership_kinds, row.ownership_kind, locale) : dash],
      ],
    },
    {
      title: f.ownerGroup,
      rows: [
        [l.columns.owner, row.owner_name ?? dash],
        [f.phone, row.owner_phone ?? dash],
      ],
    },
    {
      title: f.location,
      rows: [
        [f.province, row.province_name ?? dash],
        [f.city, row.city_name ?? dash],
        [f.district, row.district ?? dash],
        [f.address, row.address ?? dash],
        [f.locationRaw, row.location_raw ?? dash],
      ],
    },
    {
      title: f.pricing,
      rows: [
        [f.priceTotal, row.price_total ? formatToman(row.price_total, locale, t.files.units) : dash],
        [f.pricePerM2, row.price_per_m2 ? formatToman(row.price_per_m2, locale, t.files.units) : dash],
        [f.deposit, row.deposit ? formatToman(row.deposit, locale, t.files.units) : dash],
        [f.monthlyRent, row.monthly_rent ? formatToman(row.monthly_rent, locale, t.files.units) : dash],
        [f.priceStatus, row.price_status ? labelOf(vocab.price_statuses, row.price_status, locale) : dash],
        [f.priceNote, row.price_note ?? dash],
        [f.paymentTerms, row.payment_terms ?? dash],
      ],
    },
    {
      title: f.other,
      rows: [
        [f.occupancy, row.occupancy ?? dash],
        [f.vacateDate, dateText(row.vacate_date)],
        [f.contractEndDate, dateText(row.contract_end_date)],
        [f.deliveryDate, dateText(row.delivery_date)],
        [f.amenities, listText(row.amenities)],
        [f.customAmenities, listText(row.custom_amenities)],
      ],
    },
  ];
}

function sourceLabel(row: ListingRow, t: Messages): string {
  const sources = t.listings.collected.sources as Record<string, string>;
  return sources[row.source] ?? row.source;
}

export function ListingsTable({ rows, vocab, locale, t, users = [], isManager = false }: Props) {
  const l = t.listings;
  const router = useRouter();
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [openDetail, setOpenDetail] = useState<string | null>(null);
  const [openConvert, setOpenConvert] = useState<string | null>(null);
  const [rejectId, setRejectId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [bulkRejectOpen, setBulkRejectOpen] = useState(false);
  const [bulkReason, setBulkReason] = useState("");
  const [bulkAssignId, setBulkAssignId] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkError, setBulkError] = useState<string | null>(null);
  const [assignments, setAssignments] = useState<Record<string, string>>({});
  const [history, setHistory] = useState<ListingEvent[]>([]);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const selectableRows = rows.filter((row) => row.status === "new");
  const selectedIds = selectableRows
    .map((row) => row.id)
    .filter((id) => selected[id]);
  const allSelected = selectableRows.length > 0 && selectedIds.length === selectableRows.length;

  async function handleFailure(status: number, code?: string) {
    if (status === 401) { router.replace(`/${locale}/login`); return undefined; }
    return errorText(t, code);
  }

  function toggleDetail(id: string) {
    if (openDetail === id) { setOpenDetail(null); return; }
    setOpenDetail(id);
    setHistory([]);
    setHistoryError(null);
    void (async () => {
      try {
        const response = await fetch(`/api/listings/${id}/history`);
        if (!response.ok) {
          if (response.status === 401) { router.replace(`/${locale}/login`); return; }
          setHistoryError(errorText(t, "unavailable"));
          return;
        }
        setHistory((await response.json()) as ListingEvent[]);
      } catch {
        setHistoryError(errorText(t, "unavailable"));
      }
    })();
  }

  function toggleSelect(id: string) {
    setSelected((old) => ({ ...old, [id]: !old[id] }));
  }

  function toggleSelectAll() {
    const next: Record<string, boolean> = {};
    if (!allSelected) {
      for (const row of selectableRows) next[row.id] = true;
    }
    setSelected(next);
  }

  async function dismiss(id: string) {
    const reason = rejectReason.trim();
    if (!reason) return;
    setBusyId(id);
    setActionError(null);
    const result = await call(id, "dismiss", { reason });
    setBusyId(null);
    if (result.ok) {
      setRejectId(null); setRejectReason(""); setSelected((old) => ({ ...old, [id]: false }));
      router.refresh(); return;
    }
    const message = await handleFailure(result.status, result.code);
    if (message) setActionError(message);
  }

  async function runBulk(ids: string[], action: (id: string) => Promise<{ ok: boolean; status?: number }>) {
    if (ids.length === 0) return true;
    setBulkBusy(true);
    setBulkError(null);
    let failed = 0;
    for (const id of ids) {
      const result = await action(id);
      if (result.ok) {
        setSelected((old) => ({ ...old, [id]: false }));
      } else {
        failed += 1;
        if (result.status === 401) {
          setBulkBusy(false);
          router.replace(`/${locale}/login`);
          return false;
        }
      }
    }
    setBulkBusy(false);
    if (failed > 0) setBulkError(errorText(t, "unavailable"));
    router.refresh();
    return true;
  }

  async function bulkDismiss() {
    const reason = bulkReason.trim();
    if (!reason || selectedIds.length === 0) return;
    const done = await runBulk(selectedIds, (id) => call(id, "dismiss", { reason }));
    if (done) {
      setBulkRejectOpen(false);
      setBulkReason("");
    }
  }

  async function bulkAssign() {
    if (!bulkAssignId || selectedIds.length === 0) return;
    const done = await runBulk(selectedIds, (id) => call(id, "assign", { assigned_user_id: bulkAssignId }));
    if (done) setBulkAssignId("");
  }

  async function togglePin(row: ListingRow) {
    setBusyId(row.id);
    setActionError(null);
    const result = await call(row.id, row.is_pinned ? "unpin" : "pin");
    setBusyId(null);
    if (result.ok) { router.refresh(); return; }
    const message = await handleFailure(result.status, result.code);
    if (message) setActionError(message);
  }

  async function assign(id: string, currentAssigneeId: string) {
    const assignedUserId = assignments[id] ?? currentAssigneeId;
    if (assignedUserId === currentAssigneeId) return;
    setBusyId(id);
    setActionError(null);
    const result = await call(id, "assign", { assigned_user_id: assignedUserId });
    setBusyId(null);
    if (result.ok) { router.refresh(); return; }
    const message = await handleFailure(result.status, result.code);
    if (message) setActionError(message);
  }

  const priceText = (row: ListingRow) =>
    row.price_total
      ? formatToman(row.price_total, locale, t.files.units)
      : row.monthly_rent
        ? formatToman(row.monthly_rent, locale, t.files.units)
        : "—";

  return (
    <div className="listings-board">
      {actionError ? <p className="alert" role="alert">{actionError}</p> : null}
      {bulkError ? <p className="alert" role="alert">{bulkError}</p> : null}

      <div className="listings-toolbar">
        <label className="files-check">
          <input
            type="checkbox"
            checked={allSelected}
            onChange={toggleSelectAll}
            aria-label={l.selectAll}
            disabled={selectableRows.length === 0}
          />
          <span>{l.selectAll}</span>
        </label>
        {selectedIds.length > 0 ? (
          <>
            <span className="files-muted">{l.selectedCount.replace("{n}", String(selectedIds.length))}</span>
            <button type="button" className="files-btn" disabled={bulkBusy} onClick={() => { setBulkRejectOpen(!bulkRejectOpen); setBulkReason(""); }}>
              {bulkBusy ? l.bulkDismissBusy : l.bulkDismiss}
            </button>
            {isManager && users.length > 0 ? (
              <>
                <select
                  aria-label={l.bulkChooseAssignee}
                  value={bulkAssignId}
                  onChange={(e) => setBulkAssignId(e.target.value)}
                >
                  <option value="">{l.bulkChooseAssignee}</option>
                  {users.filter((user) => user.is_active).map((user) => (
                    <option key={user.id} value={user.id}>{user.full_name}</option>
                  ))}
                </select>
                <button
                  type="button"
                  className="files-btn"
                  disabled={bulkBusy || !bulkAssignId}
                  onClick={() => void bulkAssign()}
                >
                  {bulkBusy ? l.bulkAssignBusy : l.bulkAssign}
                </button>
              </>
            ) : null}
          </>
        ) : null}
      </div>

      {bulkRejectOpen && selectedIds.length > 0 ? (
        <form
          className="files-grid listing-card__inline"
          onSubmit={(e) => { e.preventDefault(); void bulkDismiss(); }}
        >
          <label className="files-field files-field--wide">
            <span>{l.dismissReasonLabel}</span>
            <textarea
              required
              maxLength={1000}
              value={bulkReason}
              onChange={(e) => setBulkReason(e.target.value)}
              placeholder={l.dismissReasonPlaceholder}
            />
          </label>
          <div className="files-actions">
            <button type="submit" className="files-btn files-btn--primary" disabled={bulkBusy || !bulkReason.trim()}>
              {bulkBusy ? l.bulkDismissBusy : l.confirmDismiss}
            </button>
            <button type="button" className="files-btn" onClick={() => setBulkRejectOpen(false)}>{l.cancel}</button>
          </div>
        </form>
      ) : null}

      {rows.map((row) => {
        const builtArea = row.built_area_m2 === null || row.built_area_m2 === "" ? null : String(row.built_area_m2);
        return (
          <article key={row.id} className={`listing-card${row.status !== "new" ? " listing-card--inactive" : ""}`}>
            <div className="listing-card__head">
              {row.status === "new" ? (
                <input
                  type="checkbox"
                  className="listing-card__check"
                  checked={Boolean(selected[row.id])}
                  onChange={() => toggleSelect(row.id)}
                  aria-label={row.title ?? row.id}
                />
              ) : <span className="listing-card__check" aria-hidden="true" />}
              <button
                type="button"
                className="listing-card__title"
                aria-expanded={openDetail === row.id}
                onClick={() => toggleDetail(row.id)}
              >
                <span className="files-badge">{sourceLabel(row, t)}</span>
                <strong>{row.title ?? "—"}</strong>
              </button>
              <span className={`listing-status listing-status--${row.status}`}>{l.statusLabel[row.status]}</span>
            </div>

            <div className="listing-card__meta">
              {row.district ? <span>{`${l.fields.district}: ${row.district}`}</span> : null}
              {row.city_name ? <span>{row.city_name}</span> : null}
              {builtArea ? <span>{`${l.fields.builtArea}: ${builtArea} m²`}</span> : null}
              <span>{priceText(row)}</span>
              <span>{`${l.columns.assignee}: ${row.assigned_user_name}`}</span>
            </div>

            <div className="listing-card__actions">
              {row.status === "new" ? (
                <>
                  {!isManager ? (
                    <button
                      type="button"
                      className={row.is_pinned ? "files-btn files-btn--primary" : "files-btn"}
                      disabled={busyId === row.id}
                      aria-pressed={row.is_pinned}
                      onClick={() => void togglePin(row)}
                    >
                      {busyId === row.id ? l.pinning : row.is_pinned ? l.unpin : l.pin}
                    </button>
                  ) : null}
                  <button
                    type="button"
                    className="files-btn"
                    disabled={busyId === row.id}
                    onClick={() => { setRejectId(rejectId === row.id ? null : row.id); setRejectReason(""); }}
                  >
                    {l.dismiss}
                  </button>
                  <button
                    type="button"
                    className="files-btn files-btn--primary"
                    onClick={() => setOpenConvert(openConvert === row.id ? null : row.id)}
                  >
                    {l.convert}
                  </button>
                </>
              ) : row.status === "converted" && row.converted_property_id ? (
                <a className="files-link" href={`/${locale}/files/${row.converted_property_id}`}>{l.openFile}</a>
              ) : <span className="files-muted">{l.statusLabel[row.status]}</span>}
              <button type="button" className="files-btn" aria-expanded={openDetail === row.id} onClick={() => toggleDetail(row.id)}>
                {openDetail === row.id ? l.hideDetails : l.showDetails}
              </button>
            </div>

            {rejectId === row.id ? (
              <form className="files-grid listing-card__inline" onSubmit={(e) => { e.preventDefault(); void dismiss(row.id); }}>
                <label className="files-field"><span>{l.dismissReasonLabel}</span>
                  <textarea required maxLength={1000} value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} placeholder={l.dismissReasonPlaceholder} />
                </label>
                <div className="files-actions">
                  <button type="submit" className="files-btn files-btn--primary" disabled={busyId === row.id || !rejectReason.trim()}>{busyId === row.id ? l.dismissing : l.confirmDismiss}</button>
                  <button type="button" className="files-btn" onClick={() => setRejectId(null)}>{l.cancel}</button>
                </div>
              </form>
            ) : null}

            {openConvert === row.id ? (
              <ConvertRow row={row} locale={locale} t={t} vocab={vocab} onDone={() => setOpenConvert(null)} />
            ) : null}

            {openDetail === row.id ? (
              <div className="listing-detail">
                {isManager && users.length > 0 && row.status !== "converted" ? (
                  <div className="files-grid listing-card__inline">
                    <label className="files-field">
                      <span>{l.assignmentLabel}</span>
                      <select
                        value={assignments[row.id] ?? row.assigned_user_id}
                        onChange={(e) => setAssignments((old) => ({ ...old, [row.id]: e.target.value }))}
                      >
                        {users.filter((user) => user.is_active).map((user) => (
                          <option key={user.id} value={user.id}>{user.full_name}</option>
                        ))}
                      </select>
                    </label>
                    <div className="files-actions">
                      <button
                        type="button"
                        className="files-btn"
                        disabled={busyId === row.id || (assignments[row.id] ?? row.assigned_user_id) === row.assigned_user_id}
                        onClick={() => void assign(row.id, row.assigned_user_id)}
                      >
                        {busyId === row.id ? l.assigning : l.assignButton}
                      </button>
                    </div>
                  </div>
                ) : null}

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
                  <a href={row.url} target="_blank" rel="noreferrer noopener" className="files-link">{l.viewOriginal}</a>
                </div>

                <div className="listing-detail__history">
                  <strong>{l.historyTitle}</strong>
                  {historyError ? <p className="alert" role="alert">{historyError}</p> : null}
                  {!historyError && history.length === 0 ? <p className="files-muted">{l.historyEmpty}</p> : null}
                  {history.map((event) => (
                    <div key={event.id} className="files-muted">
                      <div>{event.event_type === "rejected" ? l.eventRejected : l.eventAssigned} · {new Date(event.created_at).toLocaleString(locale === "fa" ? "fa-IR" : "en-GB")}</div>
                      <div>{l.actorLabel}: {event.actor.full_name}</div>
                      {event.previous_assignee ? <div>{l.previousAssigneeLabel}: {event.previous_assignee.full_name}</div> : null}
                      {event.assignee ? (
                        <div>
                          {event.event_type === "rejected" ? l.assigneeAtEventLabel : l.newAssigneeLabel}: {event.assignee.full_name}
                        </div>
                      ) : null}
                      {event.reason ? <div>{l.dismissReasonLabel}: {event.reason}</div> : null}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </article>
        );
      })}
    </div>
  );
}
