import { Button } from '../../common/Button/Button';
import { formatDateTime, formatRelative } from '../../../utils/format';
import type { AdminWorkerId, AdminWorkerRunItem } from '../../../types/admin.types';
import './WorkersPanel.scss';

/**
 * Execution history for one worker — a pure renderer over the rows the page
 * already fetched (`useWorkerRuns`). It keeps no copy of its own, so the run
 * shown in the console header and the run shown here are always the same one.
 */

interface WorkerRunsProps {
  worker: AdminWorkerId;
  items: AdminWorkerRunItem[];
  totalCount: number | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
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

export function WorkerRuns({
  worker,
  items,
  totalCount,
  loading,
  error,
  onRetry,
}: WorkerRunsProps) {
  return (
    <section className="wruns" aria-label={`${worker} execution history`}>
      <header className="wruns__bar">
        <h4 className="wruns__title">Execution history</h4>
        <span className="wruns__meta">
          {typeof totalCount === 'number'
            ? `${totalCount.toLocaleString()} run${totalCount === 1 ? '' : 's'}`
            : ''}
        </span>
      </header>

      {error ? (
        <div className="wruns__state">
          <span className="wruns__error">{error}</span>
          <Button size="sm" variant="ghost" onClick={onRetry}>
            Retry
          </Button>
        </div>
      ) : loading && items.length === 0 ? (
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
