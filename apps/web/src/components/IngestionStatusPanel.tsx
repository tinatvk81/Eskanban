import Link from "next/link";
import type {
  IngestionRunStatus,
  IngestionSourceStatus,
  IngestionStatusResponse,
} from "@/lib/ingestionTypes";

type Messages = {
  title: string;
  noRuns: string;
  sourceStatus: Record<IngestionSourceStatus, string>;
  runStatus: Record<IngestionRunStatus, string>;
  lastRun: string;
  startedAt: string;
  finishedAt: string;
  recordsSeen: string;
  listingsCreated: string;
  listingsUpdated: string;
  listingsMarkedGone: string;
  viewSource: string;
  showDetails: string;
  unavailable: string;
};

type Props = {
  locale: string;
  messages: Messages;
  data: IngestionStatusResponse | null;
  error?: string | null;
};

export function IngestionStatusPanel({
  locale,
  messages,
  data,
  error = null,
}: Props) {
  const numberFormat = new Intl.NumberFormat(
    locale === "fa" ? "fa-IR" : "en-US",
  );

  const dateFormat = new Intl.DateTimeFormat(
    locale === "fa" ? "fa-IR-u-ca-persian" : "en-US",
    { dateStyle: "medium", timeStyle: "short" },
  );

  const formatDate = (value: string | null) => {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : dateFormat.format(date);
  };

  return (
    <section
      className="ingestion-panel"
      aria-labelledby="ingestion-panel-title"
      dir={locale === "fa" ? "rtl" : "ltr"}
    >
      <h2 id="ingestion-panel-title">{messages.title}</h2>

      {error ? (
        <p className="alert" role="alert">{error}</p>
      ) : !data ? (
        <p className="files-muted">{messages.unavailable}</p>
      ) : (
        <div className="ingestion-grid">
          {data.sources.map((source) => {
            const label = locale === "fa" ? source.label_fa : source.label_en;
            return (
              <article className="card ingestion-source" key={source.key}>
                <div className="ingestion-source-heading">
                  <h3>{label}</h3>
                  <span className="ingestion-compact-status">
                    <span
                      className={`ingestion-source-status ingestion-source-status--${source.source_status}`}
                    >
                      {messages.sourceStatus[source.source_status]}
                    </span>
                    {source.last_run ? (
                      <span
                        className={`ingestion-run-status ingestion-run-status--${source.last_run.status}`}
                      >
                        {messages.lastRun}: {messages.runStatus[source.last_run.status]}
                      </span>
                    ) : null}
                  </span>
                </div>

                {source.last_run ? (
                  <details className="ingestion-extra">
                    <summary>{messages.showDetails}</summary>
                    <dl className="ingestion-details">
                      <div>
                        <dt>{messages.startedAt}</dt>
                        <dd>{formatDate(source.last_run.started_at)}</dd>
                      </div>
                      <div>
                        <dt>{messages.finishedAt}</dt>
                        <dd>{formatDate(source.last_run.finished_at)}</dd>
                      </div>
                    </dl>

                    <dl className="ingestion-counters">
                      <div>
                        <dt>{messages.recordsSeen}</dt>
                        <dd>{numberFormat.format(source.last_run.records_seen)}</dd>
                      </div>
                      <div>
                        <dt>{messages.listingsCreated}</dt>
                        <dd>{numberFormat.format(source.last_run.listings_created)}</dd>
                      </div>
                      <div>
                        <dt>{messages.listingsUpdated}</dt>
                        <dd>{numberFormat.format(source.last_run.listings_updated)}</dd>
                      </div>
                      <div>
                        <dt>{messages.listingsMarkedGone}</dt>
                        <dd>{numberFormat.format(source.last_run.listings_marked_gone)}</dd>
                      </div>
                    </dl>
                  </details>
                ) : (
                  <p className="files-muted ingestion-no-runs">
                    {messages.noRuns}
                  </p>
                )}

                <Link
                  href={`/${locale}/listings/collected?source=${source.key}`}
                  className={`ingestion-source-open ingestion-source-open--${source.key}`}
                >
                  {messages.viewSource.replace("{source}", label)}
                </Link>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
