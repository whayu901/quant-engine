// Fieldwork QC domain types — shapes mirror the backend
// (app/schemas_fieldwork.py). Fields are snake_case like the rest of types/api.ts.

export type BatchStatus =
  | 'pending' | 'importing' | 'running' | 'completed' | 'failed';

export type QcStatus =
  | 'pending' | 'pass' | 'flag' | 'review' | 'reject';

export type FlagSeverity = 'info' | 'warn' | 'critical';
export type FlagStatus = 'open' | 'confirmed' | 'dismissed';

export interface GpsBbox {
  lat_min: number;
  lat_max: number;
  lng_min: number;
  lng_max: number;
}

export interface BatchResultSummary {
  interviews: number;
  by_check: Record<string, number>;
  by_status: Record<string, number>;
  flags_total: number;
  error?: string;
}

export interface FieldworkBatch {
  id: string;
  org_id: string;
  project_id: string;
  market_id?: string | null;
  integration_id?: string | null;
  name: string;
  source: string;
  status: BatchStatus;
  rules?: QcRules | null;
  result_summary?: BatchResultSummary | null;
  created_at: string;
  completed_at?: string | null;
}

export interface Interview {
  id: string;
  org_id: string;
  project_id: string;
  batch_id: string;
  external_id?: string | null;
  interviewer_id?: string | null;
  respondent_ref?: string | null;
  started_at?: string | null;
  ended_at?: string | null;
  duration_sec?: number | null;
  gps_lat?: number | null;
  gps_lng?: number | null;
  audio_ref?: string | null;
  media_id?: string | null;
  answers?: Record<string, unknown> | null;
  qc_status: QcStatus;
  qc_score?: number | null;
  created_at: string;
}

export interface QCFlag {
  id: string;
  interview_id: string;
  batch_id: string;
  check: string;
  severity: FlagSeverity;
  detail?: Record<string, unknown> | null;
  status: FlagStatus;
  reviewer_id?: string | null;
  reviewed_at?: string | null;
  reviewer_name?: string | null;
  reason?: string | null;
  /** Reviewed before the audit trail existed: reviewer known, time not recorded. */
  review_time_unknown?: boolean;
  created_at: string;
}

export interface InterviewDetail extends Interview {
  flags: QCFlag[];
  excluded?: boolean;
  exclusion_reason?: string | null;
  history?: QCReviewEvent[];
}

export interface InterviewerScore {
  id: string;
  batch_id: string;
  interviewer_id: string;
  n_interviews: number;
  avg_duration_sec?: number | null;
  flag_rate?: number | null;
  anomaly_score?: number | null;
  computed_at?: string | null;
}

export interface InterviewerSummary {
  interviewer_id: string;
  n_interviews: number;
  avg_duration_sec?: number | null;
  flag_rate?: number | null;
  anomaly_score?: number | null;
}

export interface TrendPoint {
  time: string;
  approved: number;
  rejected: number;
}

export interface FieldworkReport {
  interviews_total: number;
  approved: number;
  fraud_rejected: number;
  ineligible: number;
  needs_review: number;
  by_check: Record<string, number>;
  interviewers: InterviewerSummary[];
  trend: TrendPoint[];
}

// Backend PaginatedResponse shape (skip/limit/has_more).
export interface FieldworkPage<T> {
  items: T[];
  total: number;
  skip: number;
  limit: number;
  has_more: boolean;
}

export interface FlagResolvePayload {
  status: 'confirmed' | 'dismissed';
  note?: string;
}

// --- QC setup (backend: fieldwork_qc/qc_setup.py) ---

/** Per-batch rules. null/absent = not set, so the matching check does not run. */
export interface QcRules {
  speeder_below?: number | null;
  too_long_above?: number | null;
  cadence_min_gap_sec?: number | null;
  straightlining_block?: string[] | null;
  duplicate_block?: string[] | null;
  /** `q1_age_in` is the original demo form; new rules use question + allowed. */
  eligibility?: { question?: string; allowed?: Array<string | number>; q1_age_in?: string[] } | null;
  gps_bbox?: GpsBbox | null;
  [other: string]: unknown;
}

export interface CheckStatus {
  check: string;
  ran: boolean;
  evaluated: number;
  total: number;
  needs_setup: boolean;
  reason?: string | null;
}

export interface SetupQuestion {
  key: string;
  answered: number;
  distinct: number;
  samples: string[];
  choices: string[];
  scale_max?: number | null;
}

export interface BatchSetup {
  batch_id: string;
  interviews: number;
  questions: SetupQuestion[];
  suggested_rating_block: string[];
  suggested_duplicate_block: string[];
  median_duration_sec?: number | null;
  gps_range?: GpsBbox | null;
  rules: QcRules;
  checks: CheckStatus[];
  reviewed_flags: number;
}

// --- CAPI import wizard (backend: app/modules/fieldwork_qc/capi, router_import.py) ---

export type ImportFieldKey =
  | 'external_id' | 'interviewer_id' | 'respondent_ref' | 'started_at' | 'ended_at'
  | 'duration_sec' | 'gps_lat' | 'gps_lng' | 'gps_combined' | 'audio_ref';

export interface ImportFieldSpec {
  columns: string[];
  date_columns?: string[];
  format?: string | null;
  unit?: string | null;
}

export interface ImportMapping {
  fields: Partial<Record<ImportFieldKey, ImportFieldSpec>>;
  answers?: { columns?: string[] | null; exclude?: string[]; renames?: Record<string, string> };
  derive_duration?: boolean;
}

export interface ImportCandidate {
  key: string;                 // builtin name, or "saved:<id>"
  kind: 'builtin' | 'saved';
  id: string | null;
  name: string;
  label: string;
  confidence: number;
  level: 'high' | 'medium' | 'low';
}

export interface ImportResolvedField {
  column: string;
  date_column: string | null;
  unit: string | null;
  format: string | null;
}

export interface ImportProblem {
  row: number;
  external_id: string | null;
  field: string;
  severity: string;
  message: string;
}

export interface ImportPreview {
  filename: string;
  headers: string[];
  detected: ImportCandidate;
  candidates: ImportCandidate[];
  profile_used: string;        // key applied, or "custom"
  mapping: ImportMapping;
  resolved: Partial<Record<ImportFieldKey, ImportResolvedField | null>>;
  sample_values: Record<string, unknown[]>;
  answer_columns: string[];
  unmapped_columns: string[];
  preview_rows: Array<Record<string, unknown>>;
  problems: ImportProblem[];
  problems_total: number;
  problem_counts: Record<string, number>;
  skipped: Array<{ row: number | null; external_id: string | null; reason: string }>;
  counts: { rows: number; importable: number; skipped: number; with_problems: number };
  warnings: string[];
}

export interface ImportProfile {
  id: string | null;
  key: string;
  name: string;
  label: string;
  source_tool?: string | null;
  builtin: boolean;
  description?: string | null;
  mapping: ImportMapping;
}

export interface ImportResult {
  import_job_id: string;
  batch_id: string;
  status: string;
  result_summary?: Record<string, unknown> | null;
  error?: string | null;
}

// --- Audit trail + ISO 20252 audit report (backend: fieldwork_qc/audit, router_audit.py) ---

export type AuditAction =
  | 'confirmed' | 'dismissed' | 'reopened' | 'note' | 'interview_excluded'
  | 'interview_reinstated' | 'rules_changed' | 'qc_run';

export interface QCReviewEvent {
  id: string;
  batch_id: string;
  interview_id?: string | null;
  flag_id?: string | null;
  actor_id?: string | null;
  actor_name?: string | null;
  action: AuditAction;
  check?: string | null;
  severity?: string | null;
  interviewer_id?: string | null;
  from_status?: string | null;
  to_status?: string | null;
  note?: string | null;
  qc_status_before?: string | null;
  qc_status_after?: string | null;
  qc_score_before?: number | null;
  qc_score_after?: number | null;
  meta?: Record<string, unknown> | null;
  created_at?: string | null;
  time_unknown?: boolean;
}

export interface AuditCheckCoverage {
  check: string; label: string; severity: string;
  flags: number; open: number; confirmed: number; dismissed: number;
}

export interface AuditReport {
  cover: {
    batch_id: string; batch_name: string; project_id: string; project_name?: string | null;
    data_source: string; batch_status: string;
    fieldwork_start?: string | null; fieldwork_end?: string | null;
    generated_at: string; generated_by?: string | null; rules_version: string;
    last_qc_run_at?: string | null;
  };
  coverage: {
    interviews_received: number; interviews_checked: number; pct_checked: number;
    flags_total: number; flags_open: number; flags_confirmed: number; flags_dismissed: number;
    flags_reviewed: number; pct_flags_reviewed: number;
    flags_by_severity: Record<string, number>;
    by_check: AuditCheckCoverage[];
    flagged_interviews: number; flagged_interviews_fully_reviewed: number;
    pct_flagged_interviews_reviewed: number;
    legacy_reviews_time_unknown: number;
    validation_complete: boolean; validation_statement: string;
  };
  outcomes: {
    passed: number; flag: number; review: number; reject: number; pending: number;
    fraud_suspected: number; fraud_confirmed: number;
    ineligible_suspected: number; ineligible_confirmed: number;
    excluded_count: number;
  };
  interviewers: {
    interviewer_id: string; interviews: number; flag_rate: number; anomaly_score: number;
    open_flags: number; confirmed_fraud_interviews: number;
    recommendation: string; recommendation_level: string;
  }[];
  log: { events_total: number; by_action: Record<string, number>;
         first_event_at?: string | null; last_event_at?: string | null };
}
