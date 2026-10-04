import { useCallback, useEffect, useState } from 'react';
import { Button } from '../../common/Button/Button';
import { ApiError, isAbortError } from '../../../services/apiClient';
import { getWorkerRuns } from '../../../services/adminService';
import { formatDateTime, formatRelative } from '../../../utils/format';
import type { AdminWorkerId, AdminWorkerRunItem, AdminWorkerRunPage } from '../../../types/admin.types';
import './WorkersPanel.scss';

/**
 * Execution history for one worker.
 *
 * Reads the existing `admin_script_runs` feed (the same rows the console's
 * run history shows) filtered to this worker's script — it never keeps a
 * second copy, and an interrupted run renders as "running" exactly the way
 * the server stored it.
 */

const PAGE_SIZE = 8;

interface WorkerRunsProps {
  worker: AdminWorkerId;
  /** Bumped after a control verb, so a freshly opened run shows up at once. */
  revision: number;
  onUnauthorized: () => void;
}

function runTone(status: string | undefined): 'ok' | 'info' | 'bad' | 'idle' {
  switch ((status ?? '').toLowerCase()) {
    case 'completed':
      return 'ok';
    case 'failed':
      return 'bad';
    case 'running':
      return 'info';
    default:
      return 'idle';
  }
}

function durationLabel(ms: number | null | undefined): string {
  if (typeof ms !== 'number' || Number.isNaN(ms) || ms < 0) return '—';
  if (ms < 1_000) return `${ms} ms`;
  if (ms < 60_000) return `${(ms / 1_000).toFixed(1)} s`;
  const minutes = Math.floor(ms / 60_000);
  const seconds = Math.round((ms % 60_000) / 1_000);
  return `${minutes} min ${seconds} s`;
}

function startedLabel(value: string | null | undefined): string {
  if (!value) return '—';
  return formatRelative(value) ?? formatDateTime(value);
}

export function WorkerRuns({ worker, revision, onUnauthorized }: WorkerRunsProps) {
  const [page, setPage] = useState<AdminWorkerRunPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  const retry = useCallback(() => setAttempt((value) => value + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setLoading(true);

    const load = async (): Promise<void> => {
      try {
        const data = await getWorkerRuns(worker, 1, PAGE_SIZE, controller.signal);
        if (!active) return;
        setPage(data);
        setError(null);
      } catch (err) {
        if (!active || isAbortError(err)) return;
        if (err instanceof ApiError && err.httpStatus === 401) {
          onUnauthorized();
          return;
        }
        setError(err instanceof Error ? err.message : 'Could not read the execution history.');
      } finally {
        if (active) setLoading(false);
      }
    };

    void load();
    return () => {
      active = false;
      controller.abort();
    };
    // onUnauthorized is a stable callback owned by the page.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [worker, revision, attempt]);

  const items = (page?.Items ?? []).filter((item) => Boolean(item?.id ?? item?.script));

  return (
    <section className="wruns" aria-label={`${worker} execution history`}>
      <header className="wruns__bar">
        <h4 className="wruns__title">Execution history</h4>
        <span className="wruns__meta">
          {typeof page?.TotalCount === 'number'
            ? `${page.TotalCount.toLocaleString()} run${page.TotalCount === 1 ? '' : 's'}`
            : ''}
        </span>
      </header>

      {error ? (
        <div className="wruns__state">
          <span className="wruns__error">{error}</span>
          <Button size="sm" variant="ghost" onClick={retry}>
            Retry
          </Button>
        </div>
      ) : loading && !page ? (
        <div className="wruns__state wruns__state--muted">Loading history…</div>
      ) : items.length === 0 ? (
        <div className="wruns__state wruns__state--muted">
          No run recorded yet — history appears after the first start or Run now.
        </div>
      ) : (
        <ol className="wruns__list">
          {items.map((item: AdminWorkerRunItem, index: number) => (
            <li className="wruns__row" key={item.id ?? `${item.startedat ?? ''}-${index}`}>
              <span className={`wruns__dot wruns__dot--${runTone(item.status)}`} aria-hidden="true" />
              <span className="wruns__script">{item.script ?? '—'}</span>
              <span className={`wruns__status wruns__status--${runTone(item.status)}`}>
                {(item.status ?? 'unknown').toLowerCase()}
              </span>
              <span className="wruns__trigger">{item.run_trigger?.trim() || '—'}</span>
              <span className="wruns__who">{item.username?.trim() || '—'}</span>
              <span className="wruns__when" title={item.startedat ?? undefined}>
                {startedLabel(item.startedat)}
              </span>
              <span className="wruns__dur">{durationLabel(item.durationms)}</span>
              <span className="wruns__msg">{item.message ?? item.error ?? ''}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
