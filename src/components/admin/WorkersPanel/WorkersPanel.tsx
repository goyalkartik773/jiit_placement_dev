import { useCallback, useMemo, useState } from 'react';
import type { ReactElement } from 'react';
import { Button } from '../../common/Button/Button';
import { Icon } from '../../common/Icon/Icon';
import { useToast } from '../../common/Toast/Toast';
import { useWorkerLogStream } from '../../../hooks/useWorkerLogStream';
import { useWorkers } from '../../../hooks/useWorkers';
import { runWorkerNow, setWorkerAutomatic, startWorker, stopWorker } from '../../../services/adminService';
import { ADMIN_WORKER_IDS } from '../../../types/admin.types';
import type { AdminWorkerId, AdminWorkerStatus } from '../../../types/admin.types';
import { formatDateTime, formatRelative } from '../../../utils/format';
import { WorkerConsole } from './WorkerConsole';
import { WorkerRuns } from './WorkerRuns';
import {
  healthLabel,
  healthTone,
  isBusyState,
  isStopped,
  metricRows,
  overviewTone,
  stateTone,
} from './workerView';
import type { ViewTone } from './workerView';
import './WorkersPanel.scss';

/**
 * Placement operations: the health banner, the three supervised services,
 * and the detail panel for the selected one (facts, metrics, live console,
 * execution history).
 *
 * Every value on this panel comes from the API — state, health reasons,
 * metrics and log rows are read as the server wrote them. The controls only
 * send the four fixed verbs; nothing here keeps a worker alive, and closing
 * the tab stops only this page's log stream.
 */

interface WorkersPanelProps {
  enabled: boolean;
  onUnauthorized: () => void;
}

type Verb = 'start' | 'stop' | 'run-now' | 'automatic';

function relative(value: string | null | undefined, fallback = '—'): string {
  if (!value) return fallback;
  return formatRelative(value) ?? formatDateTime(value);
}

function Fact({ label, value, tone }: { label: string; value: string; tone?: ViewTone }): ReactElement {
  return (
    <div className="wfact">
      <dt className="wfact__label">{label}</dt>
      <dd className={tone ? `wfact__value wfact__value--${tone}` : 'wfact__value'}>{value}</dd>
    </div>
  );
}

interface CardProps {
  status: AdminWorkerStatus;
  selected: boolean;
  busy: boolean;
  onSelect: () => void;
  onAction: (verb: Verb, automatic?: boolean) => void;
}

function WorkerCard({ status, selected, busy, onSelect, onAction }: CardProps) {
  const state = (status.state ?? 'STOPPED').toUpperCase();
  const tone = stateTone(state);
  const healthy = status.healthy !== false;
  const running = !isStopped(state);

  return (
    <article className={selected ? 'wcard is-selected' : 'wcard'}>
      <div className="wcard__top">
        <span className={`wcard__dot wcard__dot--${tone}`} aria-hidden="true" />
        <div className="wcard__ident">
          <h3 className="wcard__name">
            <button type="button" aria-expanded={selected} onClick={onSelect}>
              {status.name ?? status.worker}
            </button>
          </h3>
          <p className="wcard__desc">{status.description ?? ''}</p>
        </div>
        <span className={`wstate wstate--${tone}`}>{state}</span>
      </div>

      <p className={`wcard__health wcard__health--${healthy ? 'ok' : healthTone(status)}`}>
        <Icon name={healthy ? 'check-circle' : 'alert-circle'} size={13} />
        <span>{healthLabel(status)}</span>
      </p>

      <div className="wcard__meta">
        <button
          type="button"
          role="switch"
          aria-checked={status.automatic === true}
          className={`wswitch${status.automatic === true ? ' is-on' : ''}`}
          disabled={busy}
          title="Automatic keeps the service running on its own — independent of its health."
          onClick={() => onAction('automatic', status.automatic !== true)}
        >
          <span className="wswitch__track" aria-hidden="true">
            <span className="wswitch__knob" />
          </span>
          <span className="wswitch__label">Automatic</span>
          <span className="wswitch__value">{status.automatic === true ? 'ON' : 'OFF'}</span>
        </button>

        <span className="wcard__fact">
          <span className="wcard__fact-label">Since</span>
          <span className="wcard__fact-value">{relative(status.stateSince)}</span>
        </span>
        <span className="wcard__fact">
          <span className="wcard__fact-label">Restarts</span>
          <span className="wcard__fact-value">{(status.restartCount ?? 0).toLocaleString()}</span>
        </span>
      </div>

      <div className="wcard__actions">
        <Button
          size="sm"
          variant="soft"
          disabled={busy || running}
          title={running ? 'The service is already running' : undefined}
          onClick={() => onAction('start')}
        >
          Start
        </Button>
        <Button
          size="sm"
          variant="ghost"
          disabled={busy || isStopped(state)}
          title={isStopped(state) ? 'The service is already stopped' : undefined}
          onClick={() => onAction('stop')}
        >
          Stop
        </Button>
        <Button
          size="sm"
          variant="ghost"
          icon="zap"
          disabled={busy}
          title="Reconcile now: scan for anything missed and process it"
          onClick={() => onAction('run-now')}
        >
          Run now
        </Button>
      </div>
    </article>
  );
}

export function WorkersPanel({ enabled, onUnauthorized }: WorkersPanelProps) {
  const { showToast } = useToast();
  const { overview, initialLoading, refreshing, error, reload } = useWorkers(enabled, onUnauthorized);

  const [selected, setSelected] = useState<AdminWorkerId>('imap');
  const [busy, setBusy] = useState<AdminWorkerId | null>(null);
  const [runsRevision, setRunsRevision] = useState(0);

  const ordered = useMemo(() => {
    const items = overview?.items ?? [];
    return ADMIN_WORKER_IDS.map((id) => items.find((item) => item.worker === id)).filter(
      (item): item is AdminWorkerStatus => Boolean(item),
    );
  }, [overview]);

  const active = ordered.find((item) => item.worker === selected) ?? ordered[0] ?? null;
  const activeWorker = (active?.worker ?? selected) as AdminWorkerId;
  const metrics = useMemo(() => metricRows(active?.metrics), [active]);

  const stream = useWorkerLogStream(enabled ? activeWorker : null, enabled);

  const act = useCallback(
    async (worker: AdminWorkerId, verb: Verb, automatic?: boolean): Promise<void> => {
      setBusy(worker);
      try {
        const result =
          verb === 'start'
            ? await startWorker(worker)
            : verb === 'stop'
              ? await stopWorker(worker)
              : verb === 'run-now'
                ? await runWorkerNow(worker)
                : await setWorkerAutomatic(worker, automatic === true);

        showToast(
          result.message || (result.accepted ? 'Request accepted.' : 'The server refused the request.'),
          result.accepted ? 'success' : 'info',
        );
        setRunsRevision((value) => value + 1);
        reload();
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'The request failed.', 'error');
      } finally {
        setBusy(null);
      }
    },
    [reload, showToast],
  );

  if (initialLoading) {    return (
      <section id="workers" className="workers" aria-busy="true">
        <header className="workers__head">
          <div>
            <p className="workers__eyebrow">Operations</p>
            <h2 className="workers__title">Background services</h2>
          </div>
        </header>
        <div className="workers__grid">
          {ADMIN_WORKER_IDS.map((id) => (
            <div className="wcard wcard--skeleton" key={id}>
              <span className="wcard__pulse" />
            </div>
          ))}
        </div>
      </section>
    );
  }

  return (
    <section id="workers" className="workers" aria-label="Background services">
      <header className="workers__head">
        <div className="workers__headtext">
          <p className="workers__eyebrow">Operations</p>
          <h2 className="workers__title">Background services</h2>
        </div>
        <div className="workers__headactions">
          <span className="workers__headmeta">
            {ordered.length} service{ordered.length === 1 ? '' : 's'} · supervised by the API, not the browser
          </span>
          <Button size="sm" variant="ghost" icon="refresh" loading={refreshing} onClick={reload}>
            Refresh
          </Button>
        </div>
      </header>

      {error && ordered.length === 0 ? (
        <div className="wbanner wbanner--bad" role="alert">
          <span className="wbanner__dot" aria-hidden="true" />
          <span className="wbanner__text">Could not read the services</span>
          <span className="wbanner__meta">{error}</span>
          <Button size="sm" variant="ghost" onClick={reload}>
            Retry
          </Button>
        </div>
      ) : (
        <div
          className={`wbanner wbanner--${overviewTone(overview?.allOperational, ordered)}`}
          role="status"
        >
          <span className="wbanner__dot" aria-hidden="true" />
          <span className="wbanner__text">{overview?.health ?? 'Reading service health…'}</span>
          <span className="wbanner__meta">
            {(overview?.attnCount ?? 0) > 0
              ? `${overview?.attnCount} of ${ordered.length} need attention`
              : `${ordered.length} under supervision · heartbeat every few seconds`}
          </span>
        </div>
      )}

      <div className="workers__grid">
        {ordered.map((status) => (
          <WorkerCard
            key={status.worker}
            status={status}
            selected={status.worker === activeWorker}
            busy={busy === status.worker}
            onSelect={() => status.worker && setSelected(status.worker)}
            onAction={(verb, automatic) => status.worker && void act(status.worker, verb, automatic)}
          />
        ))}
      </div>

      {active && (
        <div className="wdetail">
          <header className="wdetail__head">
            <div className="wdetail__ident">
              <span className={`wstate wstate--${stateTone(active.state)}`}>
                {(active.state ?? 'STOPPED').toUpperCase()}
              </span>
              <h3 className="wdetail__name">{active.name ?? active.worker}</h3>
              <span className={`wdetail__health wdetail__health--${healthTone(active)}`}>
                <Icon name={active.healthy !== false ? 'check-circle' : 'alert-circle'} size={13} />
                {healthLabel(active)}
              </span>
            </div>
            <span className="wdetail__owner">
              {active.owned
                ? 'Owned by this API process'
                : isBusyState(active.state)
                  ? 'Recorded state, no live owner here'
                  : 'Not running in this API process'}
            </span>
          </header>

          {active.currentActivity && (
            <p className="wdetail__now">
              <span className="wdetail__now-label">Now</span>
              {active.currentActivity}
            </p>
          )}

          {active.lastError && (
            <p className="wdetail__error">
              <Icon name="alert-circle" size={13} />
              <span>{active.lastError}</span>
            </p>
          )}

          <div className="wdetail__facts">
            <dl className="wdetail__dl">
              <Fact label="State since" value={relative(active.stateSince)} />
              <Fact label="Last success" value={relative(active.lastSuccessAt)} />
              <Fact label="Automatic" value={active.automatic === true ? 'ON' : 'OFF'} />
              <Fact label="Restarts" value={(active.restartCount ?? 0).toLocaleString()} />
              <Fact
                label="Heartbeat"
                value={
                  typeof active.heartbeatAgeSeconds === 'number'
                    ? `${active.heartbeatAgeSeconds}s ago`
                    : '—'
                }
              />
              <Fact label="Updated" value={relative(active.updatedAt)} />
            </dl>

            {metrics.length > 0 && (
              <dl className="wdetail__dl wdetail__dl--metrics">
                {metrics.map((row) => (
                  <Fact key={row.label} label={row.label} value={row.value} />
                ))}
              </dl>
            )}
          </div>

          <WorkerConsole
            worker={activeWorker}
            lines={stream.lines}
            phase={stream.phase}
            detail={stream.detail}
            paused={stream.paused}
            pending={stream.pending}
            onPause={stream.togglePause}
            onClear={stream.clearView}
          />

          <WorkerRuns worker={activeWorker} revision={runsRevision} onUnauthorized={onUnauthorized} />
        </div>
      )}
    </section>
  );
}
