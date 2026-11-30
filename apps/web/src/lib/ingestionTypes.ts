export type IngestionSourceStatus =
  | "planned"
  | "enabled"
  | "disabled"
  | "retired";

export type IngestionRunStatus =
  | "running"
  | "succeeded"
  | "failed";

export type IngestionRun = {
  status: IngestionRunStatus;
  started_at: string;
  finished_at: string | null;
  records_seen: number;
  listings_created: number;
  listings_updated: number;
  listings_marked_gone: number;
};

export type IngestionSource = {
  key: string;
  label_fa: string;
  label_en: string;
  source_status: IngestionSourceStatus;
  last_run: IngestionRun | null;
};

export type IngestionStatusResponse = {
  sources: IngestionSource[];
};
