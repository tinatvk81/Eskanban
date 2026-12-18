import Link from "next/link";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { formatNumber } from "@/lib/format";
import { filesHref, type FileFilters } from "@/lib/propertyQuery";

type Props = {
  locale: Locale;
  t: Messages;
  page: number;
  totalPages: number;
  /** File-list filters; only needed when makeHref is not given (the /files pager). */
  filters?: FileFilters;
  /** Overrides the default /files hrefs; used by the dashboard's own table pager. */
  makeHref?: (page: number) => string;
};

export function Pagination({ locale, t, filters, page, totalPages, makeHref }: Props) {
  if (totalPages <= 1) return null;
  // Callers without makeHref always pass filters (the files list), so the cast never lies.
  const href = makeHref ?? ((p: number) => filesHref(locale, filters as FileFilters, p));
  const info = t.files.pageOf
    .replace("{page}", formatNumber(page, locale, 0))
    .replace("{pages}", formatNumber(totalPages, locale, 0));

  return (
    <nav className="files-pager" aria-label={t.files.pagination}>
      {page > 1 ? (
        <Link className="files-btn" href={href(page - 1)} rel="prev">{t.files.prev}</Link>
      ) : (
        <span className="files-btn files-btn--off" aria-disabled="true">{t.files.prev}</span>
      )}
      <span>{info}</span>
      {page < totalPages ? (
        <Link className="files-btn" href={href(page + 1)} rel="next">{t.files.next}</Link>
      ) : (
        <span className="files-btn files-btn--off" aria-disabled="true">{t.files.next}</span>
      )}
    </nav>
  );
}