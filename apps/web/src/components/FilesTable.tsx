"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import type { AdvisorOption } from "@/components/PropertyActions";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { formatArea, formatToman, labelOf } from "@/lib/format";
import type { PropertyRow, VocabItem, VocabMap } from "@/lib/propertyTypes";

type Props = {
  rows: PropertyRow[];
  vocab: VocabMap;
  locale: Locale;
  t: Messages;
  isManager: boolean;
  advisors: AdvisorOption[];
  statuses: VocabItem[];
};

type BulkActionKind = "status" | "reassign";

function PriceCell({ row, locale, t }: { row: PropertyRow; locale: Locale; t: Messages }) {
  const f = t.files;
  const money = (v: number | null) => formatToman(v, locale, f.units);
  if (row.deal_type === "rent") {
    return (
      <>
        <div>{f.deposit}: {money(row.deposit)}</div>
        <div>{f.monthlyRent}: {money(row.monthly_rent)}</div>
      </>
    );
  }
  if (row.deal_type === "mortgage") return <div>{f.deposit}: {money(row.deposit)}</div>;
  return <div>{money(row.price_total)}</div>;
}

async function callAction(propertyId: string, action: string, body?: unknown): Promise<boolean> {
  try {
    const res = await fetch(`/api/properties/${propertyId}/${action}`, {
      method: "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    return res.ok;
  } catch {
    return false;
  }
}

export function FilesTable({ rows, vocab, locale, t, isManager, advisors, statuses }: Props) {
  const f = t.files;
  const a = t.fileActions;
  const router = useRouter();

  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [bulkAction, setBulkAction] = useState<BulkActionKind>("status");
  const [bulkStatus, setBulkStatus] = useState(statuses[0]?.key ?? "");
  const [bulkAdvisor, setBulkAdvisor] = useState(advisors[0]?.id ?? "");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ success: number; failed: number } | null>(null);

  const editableRows = useMemo(() => rows.filter((r) => r.can_edit), [rows]);
  const allSelected = editableRows.length > 0 && selected.size === editableRows.length;
  const canBulkReassign = isManager && advisors.length > 0;
  const hasSelectableRows = editableRows.length > 0;

  function toggleRow(id: string) {
    setSelected((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
    setResult(null);
  }

  function toggleSelectAll() {
    setSelected((previous) =>
      previous.size === editableRows.length
        ? new Set()
        : new Set(editableRows.map((r) => r.id)),
    );
    setResult(null);
  }

  async function applyBulk() {
    if (selected.size === 0) return;
    setBusy(true);
    setResult(null);

    const ids = Array.from(selected);
    const outcomes = await Promise.allSettled(
      ids.map((id) =>
        bulkAction === "status"
          ? callAction(id, "status", { status: bulkStatus, deal_date: null })
          : callAction(id, "reassign", { owner_user_id: bulkAdvisor }),
      ),
    );

    const success = outcomes.filter((o) => o.status === "fulfilled" && o.value).length;
    const failed = outcomes.length - success;

    setBusy(false);
    setResult({ success, failed });
    setSelected(new Set());
    router.refresh();
  }

  return (
    <div className="files-table-wrap">
      {hasSelectableRows ? (
        <div className="files-actions files-bulk-toolbar">
          <label className="files-check">
            <input type="checkbox" checked={allSelected} onChange={toggleSelectAll} />
            {a.bulkSelectAll}
          </label>

          {selected.size > 0 ? (
            <>
              <span className="files-muted">
                {a.bulkSelected.replace("{count}", String(selected.size))}
              </span>

              <select
                value={bulkAction}
                onChange={(e) => setBulkAction(e.target.value as BulkActionKind)}
                disabled={busy}
                aria-label={a.bulkActionLabel}
              >
                <option value="status">{a.bulkActionStatus}</option>
                {canBulkReassign ? (
                  <option value="reassign">{a.bulkActionReassign}</option>
                ) : null}
              </select>

              {bulkAction === "status" ? (
                <select
                  value={bulkStatus}
                  onChange={(e) => setBulkStatus(e.target.value)}
                  disabled={busy}
                  aria-label={a.statusLabel}
                >
                  {statuses.map((s) => (
                    <option key={s.key} value={s.key}>{s[locale]}</option>
                  ))}
                </select>
              ) : (
                <select
                  value={bulkAdvisor}
                  onChange={(e) => setBulkAdvisor(e.target.value)}
                  disabled={busy}
                  aria-label={a.reassignLabel}
                >
                  {advisors.map((u) => (
                    <option key={u.id} value={u.id}>{u.full_name}</option>
                  ))}
                </select>
              )}

              <button
                type="button"
                className="files-btn files-btn--primary"
                disabled={busy}
                onClick={() => void applyBulk()}
              >
                {a.bulkApply}
              </button>
            </>
          ) : null}
        </div>
      ) : null}

      {busy ? (
        <p className="files-muted" role="status">
          {a.bulkWorking.replace("{count}", String(selected.size))}
        </p>
      ) : null}
      {result ? (
        <p role={result.failed > 0 ? "alert" : "status"} className={result.failed > 0 ? "alert" : "files-muted"}>
          {result.failed === 0
            ? a.bulkAllSucceeded.replace("{count}", String(result.success))
            : a.bulkResult.replace("{success}", String(result.success)).replace("{failed}", String(result.failed))}
        </p>
      ) : null}

      <table className="files-table">
        <caption className="files-sr">{f.title}</caption>
        <thead>
          <tr>
            {hasSelectableRows ? <th scope="col" className="files-sr">{a.bulkSelectAll}</th> : null}
            <th scope="col">{f.columns.kind}</th>
            <th scope="col">{f.columns.location}</th>
            <th scope="col">{f.columns.area}</th>
            <th scope="col">{f.columns.rooms}</th>
            <th scope="col">{f.columns.price}</th>
            <th scope="col">{f.columns.advisor}</th>
            <th scope="col">{f.columns.flags}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              {hasSelectableRows ? (
                <td data-label={a.bulkSelectAll}>
                  {row.can_edit ? (
                    <input
                      type="checkbox"
                      checked={selected.has(row.id)}
                      onChange={() => toggleRow(row.id)}
                      aria-label={`select ${row.id}`}
                    />
                  ) : null}
                </td>
              ) : null}
              <td data-label={f.columns.kind}>
                <span className="files-badge">{labelOf(vocab.deal_types, row.deal_type, locale)}</span>
                <div>
                  <Link href={`/${locale}/files/${row.id}`} className="files-link">{row.property_types.map((k) => labelOf(vocab.property_types, k, locale)).join("، ")}</Link>
                </div>
              </td>
              <td data-label={f.columns.location}>
                {row.city.name}
                {row.district ? <div className="files-muted">{row.district}</div> : null}
              </td>
              <td data-label={f.columns.area}>{formatArea(row.main_area_m2, locale, f.units.meter)}</td>
              <td data-label={f.columns.rooms}>{row.rooms ?? "—"}</td>
              <td data-label={f.columns.price}><PriceCell row={row} locale={locale} t={t} /></td>
              <td data-label={f.columns.advisor}>{row.owner.full_name}</td>
              <td data-label={f.columns.flags}>
                {row.is_urgent_now ? <span className="files-badge files-badge--urgent">{f.urgent}</span> : null}
                {row.shared_with_agency ? <span className="files-badge">{f.shared}</span> : null}
                {row.is_favorite ? <span className="files-badge">★ {f.favorite}</span> : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
