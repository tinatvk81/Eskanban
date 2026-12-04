"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";
import { formatToman } from "@/lib/format";
import type { CollectedListingRow } from "@/lib/collectedListingTypes";

type Props = {
  rows: CollectedListingRow[];
  locale: Locale;
  t: Messages;
};

export function CollectedListingsTable({ rows, locale, t }: Props) {
  const l = t.listings;
  const c = l.collected;
  const router = useRouter();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function adopt(id: string) {
    setBusyId(id);
    setError(null);
    try {
      const response = await fetch(`/api/listings/collected/${id}/adopt`, {
        method: "POST",
      });

      if (response.ok) {
        router.refresh();
        return;
      }

      if (response.status === 401) {
        router.replace(`/${locale}/login`);
        return;
      }

      let code: string | undefined;
      try {
        code = ((await response.json()) as { error?: { code?: string } })
          ?.error?.code;
      } catch {
        // Ignore non-JSON response bodies.
      }
      setError(errorText(t, code));
    } catch {
      setError(errorText(t, "unavailable"));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      {error ? <p className="alert" role="alert">{error}</p> : null}
      <div className="files-table-wrap">
        <table className="files-table">
          <caption className="files-sr">{c.title}</caption>
          <thead>
            <tr>
              <th scope="col">{l.columns.source}</th>
              <th scope="col">{l.columns.title}</th>
              <th scope="col">{l.columns.owner}</th>
              <th scope="col">{c.assignee}</th>
              <th scope="col">{l.columns.price}</th>
              <th scope="col">{l.columns.status}</th>
              <th scope="col">{l.columns.actions}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td data-label={l.columns.source}>
                  <span className="files-badge">{row.source}</span>
                  <div>
                    <a
                      href={row.url}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="files-link"
                    >
                      {l.viewOriginal}
                    </a>
                  </div>
                </td>
                <td data-label={l.columns.title}>
                  {row.title ?? "—"}
                  {row.district ? (
                    <div className="files-muted">{row.district}</div>
                  ) : null}
                </td>
                <td data-label={l.columns.owner}>
                  {row.owner_name ?? "—"}
                  {row.owner_phone ? (
                    <div className="files-muted">{row.owner_phone}</div>
                  ) : null}
                </td>
                <td data-label={c.assignee}>{row.assigned_user_name ?? "—"}</td>
                <td data-label={l.columns.price}>
                  {row.price_total
                    ? formatToman(row.price_total, locale, t.files.units)
                    : row.monthly_rent
                      ? formatToman(row.monthly_rent, locale, t.files.units)
                      : "—"}
                </td>
                <td data-label={l.columns.status}>
                  {row.status ? l.statusLabel[row.status] : c.notInInbox}
                  {row.is_gone ? (
                    <div className="files-muted">{c.gone}</div>
                  ) : null}
                </td>
                <td data-label={l.columns.actions}>
                  {row.status === null ? (
                    <button
                      type="button"
                      className="files-btn files-btn--primary"
                      disabled={busyId !== null}
                      onClick={() => adopt(row.id)}
                    >
                      {busyId === row.id ? c.adopting : c.adopt}
                    </button>
                  ) : row.status === "converted" &&
                    row.converted_property_id ? (
                    <a
                      className="files-link"
                      href={`/${locale}/files/${row.converted_property_id}`}
                    >
                      {l.openFile}
                    </a>
                  ) : (
                    <span className="files-muted">{c.alreadyAdded}</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
