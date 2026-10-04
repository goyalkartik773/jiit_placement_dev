import { useEffect, useMemo, useRef, useState } from 'react';
import { Button } from '../../common/Button/Button';
import { Icon } from '../../common/Icon/Icon';
import { useToast } from '../../common/Toast/Toast';
import { logLineToText, clockTime, severityTone } from './workerView';
import type { WorkerStreamPhase } from '../../../services/adminService';
import type { AdminWorkerLogLine } from '../../../types/admin.types';
import './WorkersPanel.scss';

/**
 * Live console for one worker.
 *
 * Rendering only: every row came from the SSE stream (durable rows the server
 * replayed on connect) and the toolbar operates on this view alone — Copy,
 * Export and Clear view never talk to the backend, and clearing leaves the
 * stored log and the open stream exactly as they were.
 */

/** Rows the DOM may hold after filtering. The source buffer is capped too. */
const MAX_RENDER = 500;

type SeverityFilter = 'ALL' | 'DEBUG' | 'INFO' | 'WARN' | 'ERROR';

const SEVERITIES: readonly SeverityFilter[] = ['ALL', 'DEBUG', 'INFO', 'WARN', 'ERROR'];

const CONN_LABEL: Record<WorkerStreamPhase, string> = {
  connecting: 'CONNECTING',
  live: 'LIVE',
  reconnecting: 'RECONNECTING',
  offline: 'OFFLINE',
};

function exportName(worker: string): string {
  const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
  return `${worker}-log-${stamp}.txt`;
}

interface WorkerConsoleProps {
  worker: string;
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

  return (
    <section className="wconsole" aria-label={`${worker} live log`}>
      <header className="wconsole__bar">
        <span className="wconsole__title">live log · {worker}</span>
        <span
          className={`wconsole__conn wconsole__conn--${connection}`}
          title={detail ?? undefined}
        >
          <span className="wconsole__dot" aria-hidden="true" />
          {paused ? 'PAUSED' : CONN_LABEL[phase]}
        </span>
      </header>

      <div className="wconsole__tools">
        <label className="wconsole__search">
          <Icon name="search" size={13} />
          <input
            type="search"
            value={query}
            placeholder="Filter lines"
            aria-label="Filter log lines"
            onChange={(event) => setQuery(event.target.value)}
          />
          {query && (
            <button type="button" aria-label="Clear the filter" onClick={() => setQuery('')}>
              <Icon name="x" size={12} />
            </button>
          )}
        </label>

        <select
          className="wconsole__level"
          value={severity}
          aria-label="Filter by severity"
          onChange={(event) => setSeverity(event.target.value as SeverityFilter)}
        >
          {SEVERITIES.map((level) => (
            <option key={level} value={level}>
              {level === 'ALL' ? 'All levels' : level}
            </option>
          ))}
        </select>

        <span className="wconsole__count" aria-live="polite">
          {visible.length.toLocaleString()}
          {filtering ? ` of ${lines.length.toLocaleString()}` : ''} lines
        </span>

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
        <Button size="sm" variant="ghost" icon="trash" onClick={onClear}>
          Clear view
        </Button>
      </div>

      <div className="wconsole__body" ref={bodyRef} onScroll={handleScroll}>
        {visible.length === 0 ? (
          <p className="wconsole__empty">
            {lines.length === 0
              ? 'No log lines yet — this console fills as soon as the worker reports anything.'
              : 'No line matches the current filter.'}
          </p>
        ) : (
          visible.map((line, index) => (
            <div
              // The id is the server's global sequence: stable and unique per row.
              key={line.id ?? `tail-${index}`}
              className={`wconsole__line wconsole__line--${severityTone(line.severity)}`}
            >
              <span className="wconsole__time">{clockTime(line.ts)}</span>
              <span className="wconsole__sev">{(line.severity ?? 'INFO').toUpperCase()}</span>
              <span className="wconsole__event">{line.event ?? 'log'}</span>
              <span className="wconsole__msg">{line.message}</span>
            </div>
          ))
        )}
      </div>

      {detail && phase !== 'live' && !paused && (
        <p className="wconsole__notice">{detail}</p>
      )}

      {paused && (
        <p className="wconsole__notice wconsole__notice--paused">
          Paused — the stream is still running; press Resume to catch up
          {pending > 0 ? ` (${pending} line${pending === 1 ? '' : 's'} waiting)` : ''}.
        </p>
      )}
    </section>
  );
}
