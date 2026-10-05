/**
 * Admin console presentation helpers: script labels, run-status labels,
 * duration and counter formatting.
 *
 * Everything displayed with these helpers is derived from API values — the
 * maps below only turn server keys into English labels.
 */
import type { BadgeTone } from '../components/common/Badge/Badge';
import type {
  AdminActivityStatus,
  AdminScriptKey,
} from '../types/admin.types';

export interface ScriptMeta {
  /** English label used by buttons, history rows and the timeline. */
  label: string;
}

export const SCRIPT_META: Record<AdminScriptKey, ScriptMeta> = {
  login: { label: 'Admin sign in' },
  logout: { label: 'Admin sign out' },
  jobs_sync: { label: 'Superset job sync' },
  gmail_sync: { label: 'Mailbox sync' },
  offer_sync: { label: 'Job ↔ student sync' },
  delete_gmail: { label: 'Delete mailbox' },
  delete_mappings: { label: 'Delete mappings' },
  delete_jobs: { label: 'Delete all jobs' },
};

export function scriptLabel(script: AdminScriptKey | null | undefined): string {
  return script ? (SCRIPT_META[script]?.label ?? script) : 'Unknown script';
}

export interface StatusMeta {
  label: string;
  tone: BadgeTone;
}

/**
 * Label for a STORED activity row: a row left `running` means the API
 * restarted mid-run, so it is reported as "interrupted".
 */
export function activityStatusMeta(status: AdminActivityStatus | null | undefined): StatusMeta {
  switch (status) {
    case 'completed':
      return { label: 'Completed', tone: 'success' };
    case 'failed':
      return { label: 'Failed', tone: 'danger' };
    case 'running':
      return { label: 'Interrupted', tone: 'warning' };
    default:
      return { label: 'Unknown', tone: 'neutral' };
  }
}

/** "125 ms" / "2.4 s" / "1m 05s" from a server duration; null when unknown. */
export function formatDuration(ms: number | null | undefined): string | null {
  if (typeof ms !== 'number' || !Number.isFinite(ms) || ms < 0) return null;
  if (ms < 1000) return `${Math.round(ms)} ms`;
  const seconds = ms / 1000;
  if (seconds < 60) return `${seconds.toFixed(1)} s`;
  const minutes = Math.floor(seconds / 60);
  const rest = Math.round(seconds - minutes * 60);
  return `${minutes}m ${String(rest).padStart(2, '0')}s`;
}

/** English labels for the counter keys the console's "what changed" block prints. */
const COUNTER_LABELS: Record<string, string> = {
  messagesBefore: 'messages before',
  messagesAfter: 'messages after',
  messagesAdded: 'messages added',
  messagesDeleted: 'messages deleted',
  attachmentsBefore: 'attachments before',
  attachmentsAfter: 'attachments after',
  attachmentsAdded: 'attachments added',
  fetched: 'ids fetched',
  newMessages: 'new messages',
  existingMessages: 'already stored',
  processed: 'processed',
  reviewRequired: 'awaiting review',
  failed: 'failed',
  mappingsBefore: 'mappings before',
  mappingsInserted: 'mappings inserted',
  mappingsDeleted: 'mappings deleted',
  studentsBefore: 'students before',
  studentsCleared: 'students cleared',
  studentsMapped: 'students mapped',
  studentsConsidered: 'students considered',
  studentsAdded: 'students added',
  jobsBefore: 'jobs before',
  companiesBefore: 'companies before',
  companiesCleared: 'companies cleared',
  companiesMatched: 'companies matched',
  companiesSkipped: 'companies skipped',
  companiesTouched: 'companies touched',
  extractionsDeleted: 'extractions deleted',
  duplicatesSkipped: 'duplicates skipped',
  jobsTotal: 'jobs listed',
  jobsMatched: 'jobs matched',
  jobsWithoutPlacements: 'jobs without placements',
  totalMappings: 'total mappings',
  newJobs: 'new jobs',
  jobsProcessed: 'jobs processed',
  documentsDownloaded: 'documents downloaded',
  documentsFailed: 'documents failed',
  failedJobs: 'failed jobs',
  jobsDeleted: 'jobs deleted',
  documentRowsDeleted: 'document rows',
  filesDeleted: 'files deleted',
  filesMissing: 'files missing',
  filesFailed: 'files failed',
};

export interface CounterRow {
  label: string;
  value: number;
}

/** Numeric counters with a known label, in a stable order (max `limit` rows). */
export function listCounters(counters: unknown, limit = 12): CounterRow[] {
  return pickCounters(counters, Object.keys(COUNTER_LABELS), limit);
}

/** The same lookup for an explicit key list (order = `keys` order). */
export function pickCounters(counters: unknown, keys: string[], limit = 12): CounterRow[] {
  if (!counters || typeof counters !== 'object') return [];

  const root = counters as Record<string, unknown>;
  // offer_sync nests its numbers under stats/delta/source — search one level
  // deep as well, root values winning when a key exists in both places.
  const sources: Record<string, unknown>[] = [root];
  for (const value of Object.values(root)) {
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      sources.push(value as Record<string, unknown>);
    }
  }

  const rows: CounterRow[] = [];
  for (const key of keys) {
    if (rows.length >= limit) break;
    const label = COUNTER_LABELS[key];
    if (!label) continue;
    for (const source of sources) {
      const value = source[key];
      if (typeof value === 'number' && Number.isFinite(value)) {
        rows.push({ label, value });
        break;
      }
    }
  }
  return rows;
}
