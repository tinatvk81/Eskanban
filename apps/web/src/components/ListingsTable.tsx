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
    <form onSubmit={submit} className="files-grid" style={{ marginBlockStart: "0.5rem" }}>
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

export function ListingsTable({ rows, vocab, locale, t, users = [], isManager = false }: Props) {
  const l = t.listings;
  const router = useRouter();
  const [openConvert, setOpenConvert] = useState<string | null>(null);
  const [rejectId, setRejectId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [assignments, setAssignments] = useState<Record<string, string>>({});
  const [historyId, setHistoryId] = useState<string | null>(null);
  const [history, setHistory] = useState<ListingEvent[]>([]);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function handleFailure(status: number, code?: string) {
    if (status === 401) { router.replace(`/${locale}/login`); return; }
    return errorText(t, code);
  }

  async function dismiss(id: string) {
    const reason = rejectReason.trim();
    if (!reason) return;
    setBusyId(id);
    setActionError(null);
    const result = await call(id, "dismiss", { reason });
    setBusyId(null);
    if (result.ok) {
      setRejectId(null); setRejectReason(""); router.refresh(); return;
    }
    const message = await handleFailure(result.status, result.code);
    if (message) setActionError(message);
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

  async function toggleHistory(id: string) {
    if (historyId === id) { setHistoryId(null); return; }
    setHistoryId(id); setHistory([]); setHistoryError(null);
    try {
      const response = await fetch(`/api/listings/${id}/history`);
      if (!response.ok) {
        if (response.status === 401) { router.replace(`/${locale}/login`); return; }
        setHistoryError(errorText(t, "unavailable")); return;
      }
      setHistory((await response.json()) as ListingEvent[]);
    } catch {
      setHistoryError(errorText(t, "unavailable"));
    }
  }

  return (
    <div className="files-table-wrap">
      {actionError ? <p className="alert" role="alert">{actionError}</p> : null}
      <table className="files-table">
        <caption className="files-sr">{l.title}</caption>
        <thead><tr>
          <th scope="col">{l.columns.source}</th><th scope="col">{l.columns.title}</th>
          <th scope="col">{l.columns.owner}</th><th scope="col">{l.columns.assignee}</th>
          <th scope="col">{l.columns.price}</th><th scope="col">{l.columns.status}</th>
          <th scope="col">{l.columns.actions}</th>
        </tr></thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td data-label={l.columns.source}>
                <span className="files-badge">{row.source}</span>
                <div><a href={row.url} target="_blank" rel="noreferrer noopener" className="files-link">{l.viewOriginal}</a></div>
              </td>
              <td data-label={l.columns.title}>
                {row.title ?? "—"}
                {row.district ? <div className="files-muted">{row.district}</div> : null}
                {row.deal_type ? <div>{labelOf(vocab.deal_types, row.deal_type, locale)}</div> : null}
              </td>
              <td data-label={l.columns.owner}>
                {row.owner_name ?? "—"}{row.owner_phone ? <div className="files-muted">{row.owner_phone}</div> : null}
              </td>
              <td data-label={l.columns.assignee}>
                <div>{row.assigned_user_name}</div>
                {isManager && users.length > 0 && row.status !== "converted" ? (
                  <div className="files-actions" style={{ marginBlockStart: "0.35rem" }}>
                    <select
                      aria-label={`${l.assignmentLabel}: ${row.title ?? row.id}`}
                      value={assignments[row.id] ?? row.assigned_user_id}
                      onChange={(e) => setAssignments((old) => ({ ...old, [row.id]: e.target.value }))}
                    >
                      {users.filter((u) => u.is_active).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
                    </select>
                    <button type="button" className="files-btn" disabled={busyId === row.id || (assignments[row.id] ?? row.assigned_user_id) === row.assigned_user_id} onClick={() => assign(row.id, row.assigned_user_id)}>
                      {busyId === row.id ? l.assigning : l.assignButton}
                    </button>
                  </div>
                ) : null}
              </td>
              <td data-label={l.columns.price}>
                {row.price_total ? formatToman(row.price_total, locale, t.files.units) : row.monthly_rent ? formatToman(row.monthly_rent, locale, t.files.units) : "—"}
              </td>
              <td data-label={l.columns.status}>{l.statusLabel[row.status]}</td>
              <td data-label={l.columns.actions}>
                {row.status === "new" ? (
                  <div className="files-actions">
                    {!isManager ? (
                      <button type="button" className={row.is_pinned ? "files-btn files-btn--primary" : "files-btn"} disabled={busyId === row.id} aria-pressed={row.is_pinned} onClick={() => void togglePin(row)}>
                        {busyId === row.id ? l.pinning : row.is_pinned ? l.unpin : l.pin}
                      </button>
                    ) : null}
                    <button type="button" className="files-btn" disabled={busyId === row.id} onClick={() => { setRejectId(rejectId === row.id ? null : row.id); setRejectReason(""); }}>
                      {l.dismiss}
                    </button>
                    <button type="button" className="files-btn files-btn--primary" onClick={() => setOpenConvert(openConvert === row.id ? null : row.id)}>{l.convert}</button>
                  </div>
                ) : row.status === "converted" && row.converted_property_id ? (
                  <a className="files-link" href={`/${locale}/files/${row.converted_property_id}`}>{l.openFile}</a>
                ) : <span className="files-muted">{l.statusLabel[row.status]}</span>}
                {rejectId === row.id ? (
                  <form className="files-grid" style={{ marginBlockStart: "0.5rem" }} onSubmit={(e) => { e.preventDefault(); void dismiss(row.id); }}>
                    <label className="files-field"><span>{l.dismissReasonLabel}</span>
                      <textarea required maxLength={1000} value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} placeholder={l.dismissReasonPlaceholder} />
                    </label>
                    <div className="files-actions">
                      <button type="submit" className="files-btn files-btn--primary" disabled={busyId === row.id || !rejectReason.trim()}>{busyId === row.id ? l.dismissing : l.confirmDismiss}</button>
                      <button type="button" className="files-btn" onClick={() => setRejectId(null)}>{l.cancel}</button>
                    </div>
                  </form>
                ) : null}
                {openConvert === row.id ? <ConvertRow row={row} locale={locale} t={t} vocab={vocab} onDone={() => setOpenConvert(null)} /> : null}
                <div className="files-actions" style={{ marginBlockStart: "0.4rem" }}>
                  <button type="button" className="files-btn" onClick={() => void toggleHistory(row.id)}>{historyId === row.id ? l.hideHistory : l.showHistory}</button>
                </div>
                {historyId === row.id ? (
                  <div className="files-grid" aria-live="polite">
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
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
