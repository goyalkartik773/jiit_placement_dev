import { useEffect, useMemo, useRef, useState } from 'react';
import { Button } from '../../common/Button/Button';
import { Icon } from '../../common/Icon/Icon';
import { useToast } from '../../common/Toast/Toast';
import { formatDuration } from '../../../utils/adminScripts';
import { formatDateTime, formatRelative, sentenceCase } from '../../../utils/format';
import { clockTime, logLineToText, severityTone, stateTone, WORKER_ICON } from './workerView';
import type { ViewTone } from './workerView';
import type { WorkerStreamPhase } from '../../../services/adminService';
import type { AdminWorkerLogLine, AdminWorkerRunItem } from '../../../types/admin.types';
import './WorkersPanel.scss';

/**
 * Live console for one worker.
 *
 * Rendering only: every row came from the SSE stream (durable rows the server
 * replayed on connect) and the toolbar operates on this view alone — Copy,
 * Export and Clear view never talk to the backend, and clearing leaves the
 * stored log and the open stream exactly as they were.
 *
 * The header states WHICH service this is, whether the socket is live, and
 * which run the window belongs to; the footer says when the last line landed.
 * That is what separates "connected but quiet" from "broken", because the two
 * look identical when a worker is simply between passes.
 */

/** Rows the DOM may hold after filtering. The source buffer is capped too. */
const MAX_RENDER = 500;

type SeverityFilter = 'ALL' | 'INFO' | 'WARN' | 'ERROR';

const SEVERITIES: readonly SeverityFilter[] = ['ALL', 'INFO', 'WARN', 'ERROR'];

const SEVERITY_WORD: Record<SeverityFilter, string> = {
  ALL: 'All',
  INFO: 'Info',
  WARN: 'Warning',
  ERROR: 'Error',
};

// Sentence case to match CONN_FOOTER directly below and to keep every small
// status label off tracked caps (Floor 67).
const CONN_LABEL: Record<WorkerStreamPhase, string> = {
  connecting: 'Connecting',
  live: 'Live',
  reconnecting: 'Reconnecting',
  offline: 'Offline',
};

const CONN_FOOTER: Record<WorkerStreamPhase, string> = {
  connecting: 'Connecting…',
  live: 'Live connection',
  reconnecting: 'Reconnecting…',
  offline: 'Connection lost',
};

function exportName(worker: string): string {
  const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
  return `${worker}-log-${stamp}.txt`;
}

/** "12s ago" / "3m ago" for the footer's last-line clock; null when unknown. */
function sinceLabel(value: string | undefined): string | null {
  if (!value) return null;
  const at = new Date(value).getTime();
  if (Number.isNaN(at)) return null;
  const seconds = Math.max(0, Math.round((Date.now() - at) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  return `${Math.round(minutes / 60)}h ago`;
}

interface WorkerConsoleProps {
  worker: string;
  /** Display name of the service this window belongs to (server string). */
  displayName: string;
  /** Observed state — drives the service pill and the empty-state wording. */
  state: string;
  /** Latest execution-history row, or null before the first run. */
  run: AdminWorkerRunItem | null;
  /** Real schedule published by the worker: explains a legitimately quiet log. */
  idleHint?: string | null;
  lines: AdminWorkerLogLine[];
  phase: WorkerStreamPhase;
  /** Transport-level reason for a non-live phase (never a worker status). */
  detail?: string;
  paused: boolean;
  /** Rows buffered while paused, surfaced on the Resume control. */
  pending: number;
  onPause: () => void;
  onClear: () => void;
}

export function WorkerConsole({
  worker,
  displayName,
  state,
  run,
  idleHint,
  lines,
  phase,
  detail,
  paused,
  pending,
  onPause,
  onClear,
}: WorkerConsoleProps) {
  const { showToast } = useToast();
  const [query, setQuery] = useState('');
  const [severity, setSeverity] = useState<SeverityFilter>('ALL');

  const bodyRef = useRef<HTMLDivElement>(null);
  const stickRef = useRef(true);

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    let rows = lines;

    if (severity !== 'ALL') {
      rows = rows.filter((line) => (line.severity ?? 'INFO').toUpperCase() === severity);
    }
    if (needle) {
      rows = rows.filter((line) =>
        `${line.event ?? ''} ${line.message ?? ''}`.toLowerCase().includes(needle),
      );
    }

    return rows.length > MAX_RENDER ? rows.slice(rows.length - MAX_RENDER) : rows;
  }, [lines, query, severity]);

  // Follow the tail only while the reader is already at the bottom — reading
  // back through history must not be yanked away by the next line.
  const handleScroll = (): void => {
    const el = bodyRef.current;
    if (!el) return;
    stickRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 32;
  };

  useEffect(() => {
    if (!stickRef.current || paused) return;
    const el = bodyRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [visible.length, paused]);

  const asText = (): string => visible.map(logLineToText).join('\n');

  const handleCopy = async (): Promise<void> => {
    const text = asText();
    if (!text) {
      showToast('There is nothing to copy yet.', 'info');
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      showToast(`Copied ${visible.length} line${visible.length === 1 ? '' : 's'}.`, 'success');
    } catch {
      showToast('The browser blocked clipboard access.', 'error');
    }
  };

  const handleExport = (): void => {
    const text = asText();
    if (!text) {
      showToast('There is nothing to export yet.', 'info');
      return;
    }
    const url = URL.createObjectURL(new Blob([`${text}\n`], { type: 'text/plain;charset=utf-8' }));
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = exportName(worker);
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  };

  const filtering = visible.length !== lines.length;
  const connection = paused ? 'offline' : phase;
  const serviceTone: ViewTone = stateTone(state);
  const lastLine = sinceLabel(lines[lines.length - 1]?.ts);

  // The run's database key stays off the console header: operators read
  // "started / duration / status", and the run history table is where a run
  // is selected from — a generated uuid adds nothing a person can use.
  const runParts: string[] = [];
  if (run?.startedat) {
    runParts.push(`started ${formatRelative(run.startedat) ?? formatDateTime(run.startedat)}`);
  }
  if (typeof run?.durationms === 'number') runParts.push(formatDuration(run.durationms) ?? '');
  if (run?.status) runParts.push(run.status.toLowerCase());
  const runContext = runParts.filter(Boolean).join('  ·  ');

  const emptyTitle =
    lines.length === 0
      ? state.toUpperCase() === 'STOPPED'
        ? `${displayName} is stopped`
        : 'Connected, waiting for the worker'
      : 'No line matches the current filter';

  const emptyBody =
    lines.length === 0
      ? state.toUpperCase() === 'STOPPED'
        ? `Start the service or press Run now and this console fills immediately — the stream is already connected.`
        : `The stream is connected. The first line appears the moment ${displayName} reports anything.`
      : 'Try a different search term or level.';

  return (
    <section className="wconsole" aria-label={`${displayName} live log`}>
      <header className="wconsole__head">
        <div className="wconsole__headtop">
          <span className="wconsole__title">Live logs</span>
          <span
            className={`wconsole__conn wconsole__conn--${connection}`}
            title={detail ?? undefined}
          >
            <span className="wconsole__dot" aria-hidden="true" />
            {paused ? 'Paused' : CONN_LABEL[phase]}
          </span>
        </div>

        <div className="wconsole__svc">
          <Icon name={WORKER_ICON[worker as keyof typeof WORKER_ICON] ?? 'terminal'} size={14} />
          <span className="wconsole__svc-name">{displayName}</span>
          <span className={`wconsole__svc-state wconsole__svc-state--${serviceTone}`}>
            {sentenceCase(state)}
          </span>
        </div>

        <p className="wconsole__ctx">
          <span className="wconsole__ctx-run">{runContext || 'No run recorded yet'}</span>
          {idleHint ? <span className="wconsole__ctx-idle">{idleHint}</span> : null}
        </p>
      </header>

      <div className="wconsole__tools">
        <label className="wconsole__search">
          <Icon name="search" size={14} />
          <input
            type="search"
            value={query}
            placeholder="Search logs"
            aria-label="Search log lines"
            onChange={(event) => setQuery(event.target.value)}
          />
          {query && (
            <button type="button" aria-label="Clear the search" onClick={() => setQuery('')}>
              <Icon name="x" size={12} />
            </button>
          )}
        </label>

        <div className="wconsole__levels" role="group" aria-label="Filter by level">
          {SEVERITIES.map((level) => (
            <button
              type="button"
              key={level}
              className={`wconsole__level${severity === level ? ' is-on' : ''}`}
              aria-pressed={severity === level}
              onClick={() => setSeverity(level)}
            >
              {SEVERITY_WORD[level]}
            </button>
          ))}
        </div>

        <span className="wconsole__count" aria-live="polite">
          {visible.length.toLocaleString()}
          {filtering ? ` of ${lines.length.toLocaleString()}` : ''} lines
        </span>

        <span className="wconsole__spacer" />

        <Button size="sm" variant="ghost" icon="trash" onClick={onClear}>
          Clear view
        </Button>
      </div>

      <div className="wconsole__body" ref={bodyRef} onScroll={handleScroll}>
        {visible.length === 0 ? (
          <div className="wconsole__empty">
            <p className="wconsole__empty-title">{emptyTitle}</p>
            <p className="wconsole__empty-body">{emptyBody}</p>
          </div>
        ) : (
          visible.map((line, index) => (
            <div
              // The id is the server's global sequence: stable and unique per row.
              key={line.id ?? `tail-${index}`}
              className={`wconsole__row wconsole__row--${severityTone(line.severity)}`}
            >
              <span className="wconsole__time">{clockTime(line.ts)}</span>
              <span className="wconsole__sev">{(line.severity ?? 'INFO').toUpperCase()}</span>
              <span className="wconsole__event">{line.event ?? 'log'}</span>
              <span className="wconsole__msg">{line.message}</span>
            </div>
          ))
        )}
      </div>

      <footer className="wconsole__foot">
        <span className={`wconsole__footconn wconsole__footconn--${paused ? 'offline' : phase}`}>
          <span className="wconsole__dot" aria-hidden="true" />
          {paused ? 'View paused' : CONN_FOOTER[phase]}
          {lastLine && !paused ? <span className="wconsole__ago">· last line {lastLine}</span> : null}
        </span>

        {detail && phase !== 'live' && !paused ? (
          <span className="wconsole__notice">{detail}</span>
        ) : paused ? (
          <span className="wconsole__notice">
            The stream is still running — press Resume to catch up
            {pending > 0 ? ` (${pending} line${pending === 1 ? '' : 's'} waiting)` : ''}.
          </span>
        ) : null}

        <span className="wconsole__spacer" />

        <Button size="sm" variant={paused ? 'soft' : 'ghost'} onClick={onPause}>
          {paused ? `Resume${pending > 0 ? ` (${pending})` : ''}` : 'Pause'}
        </Button>
        <Button size="sm" variant="ghost" onClick={() => void handleCopy()}>
          Copy
        </Button>
        <Button size="sm" variant="ghost" icon="download" onClick={handleExport}>
          Export
        </Button>
      </footer>
    </section>
  );
}
