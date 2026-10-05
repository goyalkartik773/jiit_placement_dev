/**
 * Response shapes of the admin endpoints (see backend/README.md).
 * The admin envelope is flat ({ success, message, ... }); the two read
 * endpoints (overview, activity) wrap their payload in `data`. The server
 * omits null values when writing, so every field below is optional and
 * components must tolerate missing data (em dash, never a guess).
 */

/** Stored state of an activity row. A row left `running` by a restart renders as "interrupted". */
export type AdminActivityStatus = 'running' | 'completed' | 'failed';

/** Script keys shared by the activity log and the single server-side run slot. */
export type AdminScriptKey =
  | 'login'
  | 'logout'
  | 'jobs_sync'
  | 'gmail_sync'
  | 'offer_sync'
  | 'delete_gmail'
  | 'delete_mappings'
  | 'delete_jobs';

/** Tones used by server `output[]` rows; unknown values are mapped to `info`. */
export type AdminOutputTone = 'cmd' | 'info' | 'success' | 'warn' | 'error';

/** One stored console row — rendered verbatim (`time` is "HH:mm:ss"). */
export interface AdminOutputLine {
  time?: string;
  tone?: AdminOutputTone;
  text?: string;
}

/** Arbitrary JSON object stored with an activity row (shape depends on the script). */
export type AdminCounters = Record<string, unknown>;

// ---------------------------------------------------------------- session --

/** POST /api/admin/login */
export interface AdminLoginResponse {
  success: boolean;
  message?: string;
  token?: string;
  username?: string;
  expiresAt?: string;
}

/** POST /api/admin/logout */
export interface AdminLogoutResponse {
  success: boolean;
  message?: string;
}

// ---------------------------------------------------------------- overview --

export interface AdminOverviewCounts {
  jobs?: number | null;
  jobsActive?: number | null;
  notices?: number | null;
  gmailMessages?: number | null;
  gmailAttachments?: number | null;
  emails?: number | null;
  emailsCanonical?: number | null;
  offers?: number | null;
  offerStudents?: number | null;
  mappings?: number | null;
  shortlistEvents?: number | null;
  shortlistStudents?: number | null;
  opportunities?: number | null;
}

/** Mailbox throughput. Rates are 0–100 (1 decimal) and null when the denominator is 0. */
export interface AdminOverviewMailbox {
  total?: number | null;
  processed?: number | null;
  reviewRequired?: number | null;
  irrelevant?: number | null;
  received?: number | null;
  failed?: number | null;
  finishedRate?: number | null;
  reviewRate?: number | null;
}

/** Canonical e-mail classification. `coverage` is 0–100 and may be null. */
export interface AdminOverviewClassification {
  canonical?: number | null;
  classified?: number | null;
  coverage?: number | null;
  shortlistedStudents?: number | null;
}

/** Last job ↔ student matching run. */
export interface AdminOverviewMatching {
  studentsConsidered?: number | null;
  studentsMapped?: number | null;
  jobsMatched?: number | null;
  jobsWithoutPlacements?: number | null;
  companiesMatched?: number | null;
  companiesSkipped?: number | null;
  lastRunAt?: string | null;
}

/** Rows that should not exist — every value must read 0 as "good". */
export interface AdminOverviewIntegrity {
  orphanMappings?: number | null;
  orphanOffers?: number | null;
  duplicateMappings?: number | null;
  blankRolls?: number | null;
}

/** Admin session facts; timestamps may be absent on a fresh database. */
export interface AdminOverviewSession {
  lastLogin?: string | null;
  previousLogin?: string | null;
  lastLogout?: string | null;
  logins?: number | null;
}

/** Newest-first, one entry per script, may be empty. */
export interface AdminOverviewLastRun {
  script?: AdminScriptKey;
  status?: AdminActivityStatus;
  message?: string;
  durationms?: number | null;
  startedat?: string | null;
  finishedat?: string | null;
}

export interface AdminOverview {
  counts?: AdminOverviewCounts;
  mailbox?: AdminOverviewMailbox;
  classification?: AdminOverviewClassification;
  matching?: AdminOverviewMatching;
  integrity?: AdminOverviewIntegrity;
  session?: AdminOverviewSession;
  lastRuns?: AdminOverviewLastRun[];
}

/** GET /api/admin/overview */
export interface AdminOverviewResponse {
  success: boolean;
  message?: string;
  data?: AdminOverview;
}

// ---------------------------------------------------------------- activity --

export interface AdminActivityItem {
  id?: string;
  script?: AdminScriptKey;
  status?: AdminActivityStatus;
  username?: string;
  message?: string;
  counters?: AdminCounters | null;
  output?: AdminOutputLine[] | null;
  error?: string | null;
  durationms?: number | null;
  startedat?: string | null;
  finishedat?: string | null;
}

/** `Items` casing mirrors the server (PagedRows contract). */
export interface AdminActivityPage {
  Items?: AdminActivityItem[];
  TotalCount?: number | null;
  Page?: number | null;
  PageSize?: number | null;
  TotalPages?: number | null;
}

/** GET /api/admin/activity?page&pageSize&script */
export interface AdminActivityResponse {
  success: boolean;
  message?: string;
  data?: AdminActivityPage;
}

export interface AdminActivityQuery {
  /** 1-based; pageSize max 100. */
  page?: number;
  pageSize?: number;
  script?: AdminScriptKey;
}

// --------------------------------------------------------------- workers --

/** The three supervised background processes — fixed ids, never free text. */
export type AdminWorkerId = 'imap' | 'superset' | 'matching';

/** All three worker ids, in the order the cards are rendered. */
export const ADMIN_WORKER_IDS: readonly AdminWorkerId[] = ['imap', 'superset', 'matching'];

/**
 * Observed state. Health is a *separate* verdict (`healthy` + `healthReason`),
 * so "Automatic ON but FAILED" stays a representable, honest combination.
 */
export type AdminWorkerState =
  | 'STOPPED'
  | 'STARTING'
  | 'RECONCILING'
  | 'RUNNING'
  | 'STOPPING'
  | 'FAILED'
  | 'DEGRADED';

/** GET /api/admin/workers — one roster row. Null fields are omitted by the server. */
export interface AdminWorkerStatus {
  worker?: AdminWorkerId;
  name?: string;
  description?: string;
  /** The intent (ON/OFF) — never used as a proxy for health. */
  automatic?: boolean;
  state?: AdminWorkerState | string;
  stateSince?: string | null;
  heartbeatAt?: string | null;
  heartbeatAgeSeconds?: number | null;
  lastSuccessAt?: string | null;
  lastError?: string | null;
  restartCount?: number | null;
  /** True only while *this* API process owns a live worker. */
  owned?: boolean;
  healthy?: boolean;
  healthReason?: string | null;
  /** Counters published by the worker itself — never invented by the client. */
  metrics?: AdminCounters | null;
  currentActivity?: string | null;
  logCursor?: number | null;
  updatedAt?: string | null;
}

export interface AdminWorkersOverview {
  items?: AdminWorkerStatus[];
  /** e.g. "ALL SYSTEMS OPERATIONAL" — a server-computed sentence, not a label. */
  health?: string;
  allOperational?: boolean;
  attnCount?: number | null;
}

export interface AdminWorkersResponse {
  success: boolean;
  message?: string;
  data?: AdminWorkersOverview;
}

export interface AdminWorkerResponse {
  success: boolean;
  message?: string;
  data?: AdminWorkerStatus;
}

/** Answer of a worker control verb (start / stop / run-now / automatic). */
export interface AdminWorkerCommandResult {
  /** Server verdict; `false` is a refusal ("already running"), not an error. */
  accepted: boolean;
  message: string;
  status: AdminWorkerStatus | null;
}

/** One durable row of `admin_worker_logs` — paged by GET, live over SSE. */
export interface AdminWorkerLogLine {
  id?: number;
  worker?: string;
  runId?: string | null;
  ts?: string;
  /** DEBUG | INFO | WARN | ERROR (unknown values render as INFO). */
  severity?: string;
  /** Machine-readable event name (watcher.started, run_now, error, …). */
  event?: string;
  message?: string;
}

/**
 * Execution history rows — the `admin_script_runs` contract (same casing as
 * the activity feed) plus `run_trigger`. `script` stays a plain string here:
 * the IMAP worker logs as `imap_watcher`, which is not an AdminScriptKey.
 */
export interface AdminWorkerRunItem {
  id?: string;
  script?: string;
  status?: string;
  username?: string;
  message?: string;
  counters?: AdminCounters | null;
  output?: AdminOutputLine[] | null;
  error?: string | null;
  durationms?: number | null;
  run_trigger?: string | null;
  startedat?: string | null;
  finishedat?: string | null;
}

/** `Items` casing mirrors the server (PagedRows contract), as in activity. */
export interface AdminWorkerRunPage {
  Items?: AdminWorkerRunItem[];
  TotalCount?: number | null;
  Page?: number | null;
  PageSize?: number | null;
  TotalPages?: number | null;
}

export interface AdminWorkerRunsResponse {
  success: boolean;
  message?: string;
  data?: AdminWorkerRunPage;
}
