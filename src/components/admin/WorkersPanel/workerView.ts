import { formatRelative } from '../../../utils/format';
import type { AdminCounters, AdminWorkerLogLine, AdminWorkerStatus } from '../../../types/admin.types';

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

export function healthLabel(status: AdminWorkerStatus): string {
  if (status.healthy !== false) return 'Healthy';
  return status.healthReason?.trim() || 'Needs attention';
}

/** Verdict of the whole roster for the banner dot (never inferred from text). */
export function overviewTone(allOperational: boolean | undefined, items: AdminWorkerStatus[]): ViewTone {
  if (allOperational) return 'ok';
  if (items.some((item) => (item.state ?? '').toUpperCase() === 'FAILED')) return 'bad';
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
