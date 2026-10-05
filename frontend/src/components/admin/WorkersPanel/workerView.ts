import { formatRelative } from '../../../utils/format';
import type {
  AdminCounters,
  AdminWorkerId,
  AdminWorkerLogLine,
  AdminWorkerStatus,
} from '../../../types/admin.types';
import type { IconName } from '../../../components/common/Icon/Icon';

/**
 * Pure presentation helpers for the worker console.
 *
 * Nothing here derives a value the server did not send: state and health come
 * straight from the roster, metrics are the counters the workers published,
 * and formatting only re-shapes them for display.
 */

/** Visual weight of a state/health signal — restrained blue/green/amber/red. */
export type ViewTone = 'ok' | 'info' | 'idle' | 'warn' | 'bad';

const STATE_TONES: Record<string, ViewTone> = {
  RUNNING: 'ok',
  RECONCILING: 'info',
  STARTING: 'info',
  STOPPING: 'idle',
  STOPPED: 'idle',
  DEGRADED: 'warn',
  FAILED: 'bad',
};

export function stateTone(state: string | undefined): ViewTone {
  return STATE_TONES[(state ?? 'STOPPED').toUpperCase()] ?? 'idle';
}

/** Health is the server's verdict — when it is false we show its reason. */
export function healthTone(status: AdminWorkerStatus): ViewTone {
  if (status.healthy !== false) return 'ok';
  return stateTone(status.state) === 'warn' ? 'warn' : 'bad';
}

// healthLabel() used to sit here, turning every row into another "Healthy".
// The banner already carries the roster verdict and the alert already carries
// the reason, so a per-card label was pure repetition — deleted with the UI
// that showed it, and nothing has asked for it since.

/**
 * Verdict of the whole roster for the banner dot — never inferred from text.
 *
 * Green is reserved for "everything is alive": a service that was stopped on
 * purpose paints the dot GRAY (it is parked, not broken), a transitional or
 * degraded service paints it amber, and only a failure paints it red.
 */
export function overviewTone(allOperational: boolean | undefined, items: AdminWorkerStatus[]): ViewTone {
  const states = items.map((item) => (item.state ?? '').toUpperCase());

  if (states.includes('FAILED')) return 'bad';
  if (
    states.includes('DEGRADED') ||
    states.includes('STARTING') ||
    states.includes('RECONCILING') ||
    states.includes('STOPPING')
  ) {
    return 'warn';
  }
  if (states.includes('STOPPED')) return 'idle';
  if (allOperational) return 'ok';
  return 'warn';
}

/** True while the worker is doing something a Start must not interrupt. */
export function isBusyState(state: string | undefined): boolean {
  const value = (state ?? '').toUpperCase();
  return value === 'STARTING' || value === 'RECONCILING' || value === 'RUNNING' || value === 'STOPPING';
}

export function isStopped(state: string | undefined): boolean {
  return (state ?? '').toUpperCase() === 'STOPPED';
}

/** "HH:mm:ss" in local time for the console gutter; invalid input → dashes. */
export function clockTime(value: string | null | undefined): string {
  if (!value) return '--:--:--';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '--:--:--';
  const pad = (part: number): string => String(part).padStart(2, '0');
  return `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

/** Console row emphasis; unknown severities stay quiet instead of shouting. */
export function severityTone(severity: string | undefined): 'error' | 'warn' | 'info' | 'dim' {
  switch ((severity ?? '').toUpperCase()) {
    case 'ERROR':
    case 'FATAL':
      return 'error';
    case 'WARN':
    case 'WARNING':
      return 'warn';
    case 'DEBUG':
      return 'dim';
    default:
      return 'info';
  }
}

/** Human label for a machine metric key (`duplicates_skipped` → "Duplicates skipped"). */
function humanize(key: string): string {
  const spaced = key.replace(/_/g, ' ').replace(/([a-z0-9])([A-Z])/g, '$1 $2');
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

const LABEL_OVERRIDES: Record<string, string> = {
  pid: 'PID',
  cycles: 'Cycles',
  watcherState: 'Watcher',
  mailbox_scanned: 'Mailbox scanned',
  duplicates_skipped: 'Duplicates skipped',
  pending_before: 'Pending before',
  jobsTotal: 'Jobs in DB',
  jobsProcessed: 'Jobs processed',
  newJobs: 'New jobs',
  documentsDownloaded: 'Documents',
  documentsFailed: 'Documents failed',
  failedJobs: 'Failed jobs',
  lastRunStatus: 'Last run',
  lastRunMessage: 'Last message',
  lastRunId: 'Last run id',
  lastSyncId: 'Last sync id',
  lastDurationMs: 'Last duration',
  lastRunAt: 'Last run',
  nextRunAt: 'Next run',
  lastReconcileAt: 'Last reconcile',
  watcherUpdatedAt: 'Watcher updated',
};

/**
 * Metrics worth showing first. The workers publish what they actually
 * measured, so this only decides *order* — a key nobody publishes is skipped,
 * never substituted.
 */
const PREFERRED_KEYS: readonly string[] = [
  'pid',
  'cycles',
  'watcherState',
  'mailbox_scanned',
  'duplicates_skipped',
  'processed',
  'pending_before',
  'jobsTotal',
  'jobsProcessed',
  'newJobs',
  'documentsDownloaded',
  'documentsFailed',
  'failedJobs',
  'lastRunStatus',
  'lastRunMessage',
  'lastDurationMs',
  'lastRunAt',
  'nextRunAt',
  'lastReconcileAt',
  'watcherUpdatedAt',
];

/** Shown separately as the "now" line, so it is not repeated as a metric. */
const RESERVED_KEYS = new Set(['currentActivity']);

const MAX_METRIC_ROWS = 6;

function isScalar(value: unknown): value is string | number | boolean {
  return typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean';
}

function displayValue(key: string, value: string | number | boolean): string {
  if (key.endsWith('At') && typeof value === 'string') {
    return formatRelative(value) ?? value;
  }
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value === 'number') return value.toLocaleString();
  const text = value.trim();
  return text.length > 64 ? `${text.slice(0, 63)}…` : text || '—';
}

export interface MetricRow {
  label: string;
  value: string;
}

/**
 * Flatten one level of the metrics object into a bounded row list: top-level
 * scalars win over nested ones (so a worker's own summary beats a raw cycle
 * blob), preferred keys come first, and at most six rows survive.
 */
export function metricRows(metrics: AdminCounters | null | undefined): MetricRow[] {
  if (!metrics) return [];

  const top: Record<string, string | number | boolean> = {};
  const nested: Record<string, string | number | boolean> = {};

  for (const [key, value] of Object.entries(metrics)) {
    if (RESERVED_KEYS.has(key)) continue;

    if (isScalar(value)) {
      top[key] = value;
    } else if (value && typeof value === 'object' && !Array.isArray(value)) {
      for (const [childKey, childValue] of Object.entries(value as Record<string, unknown>)) {
        if (RESERVED_KEYS.has(childKey) || !isScalar(childValue)) continue;
        if (!(childKey in top) && !(childKey in nested)) nested[childKey] = childValue;
      }
    }
  }

  const ordered: string[] = [];
  for (const key of PREFERRED_KEYS) {
    if (key in top) ordered.push(key);
    else if (key in nested) ordered.push(key);
  }
  for (const key of Object.keys(top)) if (!ordered.includes(key)) ordered.push(key);
  for (const key of Object.keys(nested)) if (!ordered.includes(key)) ordered.push(key);

  return ordered.slice(0, MAX_METRIC_ROWS).map((key) => {
    const value = key in top ? top[key] : nested[key];
    return { label: LABEL_OVERRIDES[key] ?? humanize(key), value: displayValue(key, value) };
  });
}

/** Console row → one printable line (used by copy and by the file export). */
export function logLineToText(line: AdminWorkerLogLine): string {
  return [
    line.ts ?? '',
    (line.severity ?? 'INFO').toUpperCase(),
    line.event ?? '',
    line.message ?? '',
  ]
    .join(' ')
    .trim();
}

// ---------------------------------------------------- service presentation --

/** One recognisable glyph per service — identity, not decoration. */
export const WORKER_ICON: Record<AdminWorkerId, IconName> = {
  imap: 'inbox',
  superset: 'briefcase',
  matching: 'users',
};

/** Walk a nested metrics path; anything missing is simply "not published". */
function readValue(metrics: AdminCounters | null | undefined, path: readonly string[]): unknown {
  let node: unknown = metrics;
  for (const key of path) {
    if (node === null || node === undefined || typeof node !== 'object') return null;
    node = (node as Record<string, unknown>)[key];
  }
  return node ?? null;
}

/** Same walk for a nested string (the `nextRunAt` schedule). */
function readText(metrics: AdminCounters | null | undefined, path: readonly string[]): string | null {
  const node = readValue(metrics, path);
  return typeof node === 'string' && node.trim() ? node.trim() : null;
}

export interface KeyMetric {
  label: string;
  value: string;
}

interface MetricCandidate {
  label: string;
  path: readonly string[];
  /** `time` renders as a relative string, `text` verbatim, `count` as a number. */
  kind?: 'count' | 'time' | 'text';
}

/**
 * The numbers that actually describe each service, most significant first.
 *
 * A key the worker never published is skipped — never substituted — so a card
 * can show one number (or none) rather than a plausible-looking invention.
 * Paths reach two levels deep because the offer-sync counters nest their
 * `stats` and `integrity` groups.
 */
const SERVICE_METRICS: Record<AdminWorkerId, readonly MetricCandidate[]> = {
  imap: [
    { label: 'Mailbox scanned', path: ['lastReconcile', 'mailbox_scanned'] },
    { label: 'Pending', path: ['lastReconcile', 'pending_before'] },
    { label: 'Duplicates skipped', path: ['lastReconcile', 'duplicates_skipped'] },
    { label: 'Cycles', path: ['cycles'] },
    { label: 'New mail', path: ['lastReconcile', 'new_messages'] },
    { label: 'Watcher', path: ['watcherState'], kind: 'text' },
  ],
  superset: [
    // `jobsTotal` is the SuperSet listing the pass walked, NOT the row count
    // of the jobs table — labelling it "in DB" would contradict the inventory
    // strip a few hundred pixels below.
    { label: 'Listings', path: ['jobsTotal'] },
    { label: 'New jobs', path: ['newJobs'] },
    { label: 'Documents', path: ['documentsDownloaded'] },
    { label: 'Documents failed', path: ['documentsFailed'] },
    { label: 'Failed jobs', path: ['failedJobs'] },
    { label: 'Next run', path: ['nextRunAt'], kind: 'time' },
  ],
  matching: [
    { label: 'Mappings', path: ['lastCounters', 'stats', 'totalMappings'] },
    { label: 'Unmatched', path: ['lastCounters', 'stats', 'jobsWithoutPlacements'] },
    { label: 'Students mapped', path: ['lastCounters', 'stats', 'studentsMapped'] },
    { label: 'Duplicate rows', path: ['lastCounters', 'integrity', 'duplicateMappings'] },
    { label: 'Companies matched', path: ['lastCounters', 'stats', 'companiesMatched'] },
    { label: 'Next run', path: ['nextRunAt'], kind: 'time' },
  ],
};

function candidateValue(candidate: MetricCandidate, metrics: AdminCounters | null | undefined): string | null {
  const value = readValue(metrics, candidate.path);

  if (candidate.kind === 'time') {
    return typeof value === 'string' ? formatRelative(value) ?? value : null;
  }
  if (candidate.kind === 'text') {
    return typeof value === 'string' && value.trim() ? value.trim() : null;
  }
  return typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString() : null;
}

/** Every published value for one service, in the order above. */
function serviceValues(worker: AdminWorkerId, metrics: AdminCounters | null | undefined): KeyMetric[] {
  const out: KeyMetric[] = [];
  for (const candidate of SERVICE_METRICS[worker] ?? []) {
    const value = candidateValue(candidate, metrics);
    if (value !== null) out.push({ label: candidate.label, value });
  }
  return out;
}

/** Headline pair on the service card. */
export function cardMetrics(
  worker: AdminWorkerId,
  metrics: AdminCounters | null | undefined,
): KeyMetric[] {
  return serviceValues(worker, metrics).slice(0, 2);
}

/**
 * The rest of the published values for the detail panel — deliberately the
 * slice AFTER the card's pair, so the two surfaces never repeat a number that
 * is already visible a few hundred pixels above.
 */
export function detailMetrics(
  worker: AdminWorkerId,
  metrics: AdminCounters | null | undefined,
): KeyMetric[] {
  return serviceValues(worker, metrics).slice(2, 7);
}

/** True when `nextRunAt` is a timestamp that has not passed yet. */
function nextRunIsFuture(metrics: AdminCounters | null | undefined): boolean {
  const raw = readText(metrics, ['nextRunAt']);
  if (!raw) return false;
  const at = new Date(raw).getTime();
  return Number.isFinite(at) && at > Date.now();
}

/** "18:03" — a schedule the worker published, formatted for the console strip. */
export function clockLabel(value: string | null | undefined): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  const pad = (part: number): string => String(part).padStart(2, '0');
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export interface ServiceAction {
  /** `logs` is not a worker verb — it selects the service and shows its console. */
  key: 'start' | 'stop' | 'run-now' | 'logs';
  label: string;
  /** `primary` is the state's obvious next move; `secondary` is the quiet one. */
  role: 'primary' | 'secondary';
  disabled: boolean;
  title?: string;
}

/**
 * State-aware controls: the interface only offers what the current state can
 * actually do. A moving worker gets Stop, a live worker gets Run now, and a
 * stopped or failed worker gets Start/Retry — never three equal-weight buttons.
 */
export function cardActions(state: string | undefined, busy: boolean): ServiceAction[] {
  const value = (state ?? 'STOPPED').toUpperCase();

  if (value === 'STOPPING') {
    return [{ key: 'stop', label: 'Stopping…', role: 'primary', disabled: true }];
  }

  if (value === 'STARTING' || value === 'RECONCILING') {
    return [
      { key: 'run-now', label: 'Working…', role: 'primary', disabled: true },
      {
        key: 'stop',
        label: 'Stop',
        role: 'secondary',
        disabled: busy,
        title: 'Stop as soon as the current pass finishes',
      },
    ];
  }

  if (value === 'RUNNING') {
    return [
      {
        key: 'run-now',
        label: 'Run now',
        role: 'primary',
        disabled: busy,
        title: 'Reconcile now — scan for anything missed and process it',
      },
      { key: 'stop', label: 'Stop', role: 'secondary', disabled: busy },
    ];
  }

  const actions: ServiceAction[] = [
    {
      key: 'start',
      label: value === 'STOPPED' ? 'Start' : 'Retry',
      role: 'primary',
      disabled: busy,
      title:
        value === 'STOPPED'
          ? undefined
          : 'Start the service again — this also clears its failure budget',
    },
  ];

  // A service that broke gets a way to read why (the spec's "Reason +
  // [Retry][View logs]"): the reason is printed above the facts, but the log
  // behind it is the actual answer. A parked service does not need the button
  // — it has no failure to explain and its console is directly below.
  if (value !== 'STOPPED') {
    actions.push({ key: 'logs', label: 'View logs', role: 'secondary', disabled: false });
  }

  return actions;
}

export interface ActivityBlock {
  label: string;
  text: string;
  tone: ViewTone;
}

/**
 * "What is it doing right now?" — assembled only from published state:
 * `currentActivity` while a pass runs, the worker's own `nextRunAt` while it
 * waits, and the stored reason when it is not healthy. Nothing is invented.
 */
export function activityBlock(status: AdminWorkerStatus): ActivityBlock {
  const state = (status.state ?? 'STOPPED').toUpperCase();
  const activity = status.currentActivity?.trim();

  if (state === 'STOPPED') {
    return {
      label: 'IDLE',
      text: status.automatic
        ? 'Not running — Automatic is on, so the API resumes it by itself.'
        : 'Not running — Automatic is off, so it stays stopped until you start it.',
      tone: 'idle',
    };
  }

  if (state === 'FAILED' || state === 'DEGRADED') {
    // The label has to name the real state — printing STOPPED under a red
    // FAILED pill contradicts the only other thing on screen that knows.
    // The reason itself lives in the alert immediately below this block, so
    // this line answers "what is it doing" rather than repeating the error.
    return {
      label: state,
      text: status.automatic
        ? 'Not running — it stopped after repeated failures. Automatic will start it again.'
        : 'Not running — it stopped after repeated failures. Automatic is off, so start it manually.',
      tone: state === 'FAILED' ? 'bad' : 'warn',
    };
  }

  if (activity) return { label: 'WORKING', text: activity, tone: 'info' };

  if (state === 'RUNNING' || state === 'RECONCILING') {
    const next = clockLabel(readText(status.metrics, ['nextRunAt']));
    if (next) {
      return { label: 'IDLE', text: `No pass running — next scheduled pass at ${next}.`, tone: 'idle' };
    }
    if (nextRunIsFuture(status.metrics)) {
      return { label: 'IDLE', text: 'No pass running — waiting for the next scheduled pass.', tone: 'idle' };
    }
    return { label: 'IDLE', text: 'No pass running — the worker is between cycles.', tone: 'idle' };
  }

  if (state === 'STOPPING') return { label: 'STOPPING', text: 'Finishing the current pass before it stops.', tone: 'idle' };

  return { label: state, text: 'Starting up…', tone: 'info' };
}

/**
 * Console footnote for a worker that is alive but between passes.
 *
 * A quiet log is only trustworthy when the reader can see WHY it is quiet —
 * this is the worker's own schedule, not an inference, and it is never shown
 * for a worker that is not running (an absent schedule is simply absent).
 */
export function nextPassHint(status: AdminWorkerStatus): string | null {
  const state = (status.state ?? 'STOPPED').toUpperCase();
  if (state !== 'RUNNING' && state !== 'RECONCILING' && state !== 'STARTING') return null;
  const next = clockLabel(readText(status.metrics, ['nextRunAt']));
  return next ? `next pass at ${next}` : null;
}

/**
 * Where each service publishes its own "I just did something" timestamp.
 *
 * The worker's `success_at` column is NOT it: the IMAP watcher only records a
 * success when it reconciles or is run by hand, while its child process files
 * a cycle every minute. Using `success_at` there would show a live service as
 * "last activity 6 hours ago". Ordered most-recent-work first; anything that
 * is not a parseable date is skipped rather than guessed.
 */
const LAST_ACTIVITY_PATHS: Record<AdminWorkerId, readonly (readonly string[])[]> = {
  imap: [['lastCycle', 'at'], ['watcherUpdatedAt'], ['lastReconcileAt']],
  superset: [],
  matching: [],
};

function asDate(value: unknown): string | null {
  if (typeof value !== 'string' || !value.trim()) return null;
  return Number.isNaN(new Date(value).getTime()) ? null : value;
}

/** The most recent moment this service demonstrably did its job. */
export function lastActivityAt(status: AdminWorkerStatus): string | null {
  for (const path of LAST_ACTIVITY_PATHS[status.worker ?? 'imap'] ?? []) {
    const found = asDate(readValue(status.metrics, path));
    if (found) return found;
  }
  return (
    asDate(status.lastSuccessAt) ?? asDate(status.stateSince) ?? asDate(status.updatedAt)
  );
}
