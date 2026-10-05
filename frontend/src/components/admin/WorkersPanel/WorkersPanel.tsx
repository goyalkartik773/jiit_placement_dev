import { useCallback, useMemo, useState } from 'react';
import type { ReactElement } from 'react';
import { Button } from '../../common/Button/Button';
import { Icon } from '../../common/Icon/Icon';
import { useToast } from '../../common/Toast/Toast';
import { useWorkerLogStream } from '../../../hooks/useWorkerLogStream';
import { useWorkerRuns } from '../../../hooks/useWorkerRuns';
import { useWorkers } from '../../../hooks/useWorkers';
import { runWorkerNow, setWorkerAutomatic, startWorker, stopWorker } from '../../../services/adminService';
import { ADMIN_WORKER_IDS } from '../../../types/admin.types';
import type { AdminWorkerId, AdminWorkerStatus } from '../../../types/admin.types';
import { formatDateTime, formatRelative } from '../../../utils/format';
import { WorkerConsole } from './WorkerConsole';
import {
  activityBlock,
  cardActions,
  cardMetrics,
  detailMetrics,
  healthTone,
  lastActivityAt,
  nextPassHint,
  overviewTone,
  stateTone,
  WORKER_ICON,
} from './workerView';
import type { ViewTone } from './workerView';
import './WorkersPanel.scss';

/**
 * Placement operations: the system health strip, the three supervised
 * services, and the operational panel for the selected one (activity, facts,
 * metrics, live console).
 *
 * Every value on this panel comes from the API — state, health reasons,
 * metrics and log rows are read as the server wrote them. The controls only
 * send the four fixed verbs; nothing here keeps a worker alive, and closing
 * the tab stops only this page's log stream.
 *
 * There is deliberately no run table here: the page's one history is the
 * ACTIVITY section below this component, and "View full history" jumps to it.
 */

interface WorkersPanelProps {
  enabled: boolean;
  /** Which service the operational panel is showing — owned by the page. */
  selected: AdminWorkerId;
  onSelect: (worker: AdminWorkerId) => void;
  /**
   * Select the service AND bring its console on screen. Separate from
   * `onSelect` on purpose: clicking a card is a selection and must not yank
   * the page down, while an explicit "View logs" is a navigation.
   */
  onViewLogs: (worker: AdminWorkerId) => void;
  /** Raised after a control verb so the page can refresh counts and activity. */
  onRunChanged: () => void;
  onUnauthorized: () => void;
}

type Verb = 'start' | 'stop' | 'run-now' | 'automatic';

function relative(value: string | null | undefined, fallback = '—'): string {
  if (!value) return fallback;
  return formatRelative(value) ?? formatDateTime(value);
}

/** Server health sentence ("ALL SYSTEMS OPERATIONAL") → sentence case. */
function sentenceCase(value: string): string {
  const text = value.trim().toLowerCase();
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : text;
}

function Fact({ label, value, tone }: { label: string; value: string; tone?: ViewTone }): ReactElement {
  return (
    <div className="wfact">
      <dt className="wfact__label">{label}</dt>
      <dd className={tone ? `wfact__value wfact__value--${tone}` : 'wfact__value'}>{value}</dd>
    </div>
  );
}

/** Automatic is an intent, not a health signal — it never carries a state colour. */
function AutoSwitch({
  status,
  busy,
  onToggle,
}: {
  status: AdminWorkerStatus;
  busy: boolean;
  onToggle: (next: boolean) => void;
}) {
  const on = status.automatic === true;
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      className={`wswitch${on ? ' is-on' : ''}`}
      disabled={busy}
      title="Automatic keeps the service running on its own — independent of its health."
      onClick={(event) => {
        event.stopPropagation();
        onToggle(!on);
      }}
    >
      <span className="wswitch__track" aria-hidden="true">
        <span className="wswitch__knob" />
      </span>
      <span className="wswitch__label">Automatic</span>
      <span className="wswitch__value">{on ? 'ON' : 'OFF'}</span>
    </button>
  );
}

interface CardProps {
  status: AdminWorkerStatus;
  selected: boolean;
  busy: boolean;
  onSelect: () => void;
  onViewLogs: () => void;
  onAction: (verb: Verb, automatic?: boolean) => void;
}

/**
 * One service panel. The controls are derived from the observed state: a live
 * worker offers Run now + Stop, a moving one offers Stop, a stopped or failed
 * one offers Start/Retry — never three equal-weight buttons.
 */
function WorkerCard({ status, selected, busy, onSelect, onViewLogs, onAction }: CardProps) {
  const worker = status.worker as AdminWorkerId;
  const state = (status.state ?? 'STOPPED').toUpperCase();
  const tone = stateTone(state);
  const metrics = cardMetrics(worker, status.metrics);
  const actions = cardActions(state, busy);
  const unhealthy = status.healthy === false;
  const lastActivity = lastActivityAt(status);

  return (
    <article
      className={selected ? 'wcard is-selected' : 'wcard'}
      onClick={onSelect}
      aria-current={selected ? 'true' : undefined}
    >
      <div className="wcard__head">
        <span className={`wcard__icon wcard__icon--${tone}`} aria-hidden="true">
          <Icon name={WORKER_ICON[worker] ?? 'terminal'} size={16} />
        </span>

        <div className="wcard__ident">
          <h3 className="wcard__name">
            <button
              type="button"
              aria-expanded={selected}
              onClick={(event) => {
                event.stopPropagation();
                onSelect();
              }}
            >
              {status.name ?? worker}
            </button>
          </h3>
          <p className="wcard__desc">{status.description ?? ''}</p>
        </div>

        <span className={`wstate wstate--${tone}`}>{state}</span>
      </div>

      {metrics.length > 0 && (
        <div className="wcard__metrics">
          {metrics.map((metric) => (
            <span className="wmetric" key={metric.label}>
              <span className="wmetric__value">{metric.value}</span>
              <span className="wmetric__label">{metric.label}</span>
            </span>
          ))}
        </div>
      )}

      <div className="wcard__meta">
        <span className="wcard__when">
          <span className="wcard__when-label">Last activity</span>
          <span className="wcard__when-value">{relative(lastActivity)}</span>
        </span>
        <AutoSwitch status={status} busy={busy} onToggle={(next) => onAction('automatic', next)} />
      </div>

      {unhealthy && (
        <p className={`wcard__alert wcard__alert--${healthTone(status)}`}>
          <Icon name="alert-circle" size={13} />
          <span>{status.healthReason?.trim() || 'Needs attention'}</span>
        </p>
      )}

      <div className="wcard__actions">
        {actions.map((action) => (
          <Button
            key={action.key}
            size="sm"
            variant={action.role === 'primary' ? 'primary' : 'ghost'}
            disabled={action.disabled}
            title={action.title}
            onClick={(event) => {
              event.stopPropagation();
              // `logs` navigates to the console — it never drives the worker.
              if (action.key === 'logs') onViewLogs();
              else onAction(action.key);
            }}
          >
            {action.label}
          </Button>
        ))}
      </div>
    </article>
  );
}

export function WorkersPanel({
  enabled,
  selected,
  onSelect,
  onViewLogs,
  onRunChanged,
  onUnauthorized,
}: WorkersPanelProps) {
  const { showToast } = useToast();
  const { overview, initialLoading, refreshing, error, reload } = useWorkers(enabled, onUnauthorized);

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

  const stream = useWorkerLogStream(enabled ? activeWorker : null, enabled);
  const runs = useWorkerRuns(enabled ? activeWorker : null, runsRevision, onUnauthorized);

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
        onRunChanged();
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'The request failed.', 'error');
      } finally {
        setBusy(null);
      }
    },
    [onRunChanged, reload, showToast],
  );

  const goActivity = useCallback(() => {
    // Instant, not smooth: a smooth programmatic scroll is a no-op here, which
    // would leave the button silently doing nothing. Jumping straight to the
    // section is also the right feel for a control surface.
    document.getElementById('activity')?.scrollIntoView({ block: 'start' });
  }, []);

  // Computed once so the label and the sentence can never come apart.
  const activeActivity = active ? activityBlock(active) : null;

  // ---- system health strip: one verdict, one supporting line ---------------
  const healthyCount = ordered.filter((item) => item.healthy !== false).length;
  const heartbeatAge = ordered.reduce((max, item) => {
    const age = item.heartbeatAgeSeconds;
    return typeof age === 'number' && age > max ? age : max;
  }, 0);

  const healthHeadline = overview?.allOperational
    ? 'All systems operational'
    : overview?.health
      ? sentenceCase(overview.health)
      : 'Reading service health…';

  // A parked service must not be counted as "healthy" just because it has no
  // error condition — the second line says exactly how many are actually up.
  const stoppedCount = ordered.filter(
    (item) => (item.state ?? '').toUpperCase() === 'STOPPED',
  ).length;
  const runningCount = ordered.length - stoppedCount;

  const healthMeta = [
    stoppedCount > 0
      ? `${runningCount} of ${ordered.length} running · ${stoppedCount} stopped`
      : overview?.allOperational
        ? `${ordered.length} services healthy`
        : `${healthyCount} of ${ordered.length} services healthy`,
    heartbeatAge > 0 ? `heartbeat ${heartbeatAge}s ago` : null,
  ]
    .filter(Boolean)
    .join(' · ');

  if (initialLoading) {
    return (
      <section id="workers" className="workers" aria-busy="true">
        <header className="workers__head">
          <div>
            <p className="workers__eyebrow">Services</p>
            <h2 className="workers__title">Automated pipeline</h2>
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
    <section id="workers" className="workers" aria-label="Automated services">
      <header className="workers__head">
        <div className="workers__headtext">
          <p className="workers__eyebrow">Services</p>
          <h2 className="workers__title">Automated pipeline</h2>
        </div>
        <span className="workers__headmeta">
          Supervised by the API, not the browser
        </span>
      </header>

      {error && ordered.length === 0 ? (
        <div className="wbanner wbanner--bad" role="alert">
          <span className="wbanner__dot" aria-hidden="true" />
          <span className="wbanner__text">
            <span className="wbanner__head">Could not read the services</span>
            <span className="wbanner__meta">{error}</span>
          </span>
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
          <span className="wbanner__text">
            <span className="wbanner__head">{healthHeadline}</span>
            <span className="wbanner__meta">{healthMeta}</span>
          </span>
          {refreshing ? <span className="wbanner__busy">Updating…</span> : null}
        </div>
      )}

      <div className="workers__grid">
        {ordered.map((status) => (
          <WorkerCard
            key={status.worker}
            status={status}
            selected={status.worker === activeWorker}
            busy={busy === status.worker}
            onSelect={() => status.worker && onSelect(status.worker)}
            onViewLogs={() => status.worker && onViewLogs(status.worker)}
            onAction={(verb, automatic) => status.worker && void act(status.worker, verb, automatic)}
          />
        ))}
      </div>

      {active && (
        <div className="wdetail">
          <header className="wdetail__head">
            <span
              className={`wcard__icon wcard__icon--${stateTone(active.state)}`}
              aria-hidden="true"
            >
              <Icon name={WORKER_ICON[activeWorker] ?? 'terminal'} size={17} />
            </span>

            <div className="wdetail__ident">
              <div className="wdetail__titlerow">
                <h3 className="wdetail__name">{active.name ?? active.worker}</h3>
                <span className={`wstate wstate--${stateTone(active.state)}`}>
                  {(active.state ?? 'STOPPED').toUpperCase()}
                </span>
              </div>
              <p className="wdetail__desc">{active.description ?? ''}</p>
            </div>

            <div className="wdetail__actions">
              {cardActions((active.state ?? 'STOPPED').toUpperCase(), busy === activeWorker).map(
                (action) => (
                  <Button
                    key={`detail-${action.key}`}
                    size="sm"
                    variant={action.role === 'primary' ? 'primary' : 'ghost'}
                    disabled={action.disabled}
                    title={action.title}
                    onClick={() => {
                      if (action.key === 'logs') onViewLogs(activeWorker);
                      else void act(activeWorker, action.key, undefined);
                    }}
                  >
                    {action.label}
                  </Button>
                ),
              )}
              <Button size="sm" variant="ghost" onClick={goActivity}>
                View full history
              </Button>
            </div>
          </header>

          <section className={`wdetail__now wdetail__now--${activeActivity?.tone ?? 'idle'}`}>
            <p className="wdetail__now-label">{activeActivity?.label ?? 'IDLE'}</p>
            <p className="wdetail__now-text">{activeActivity?.text ?? '—'}</p>
          </section>

          {active.healthy === false && (active.lastError?.trim() || active.healthReason?.trim()) ? (
            <p className={`wdetail__alert wdetail__alert--${healthTone(active)}`}>
              <Icon name="alert-circle" size={14} />
              <span>{active.lastError?.trim() || active.healthReason?.trim()}</span>
            </p>
          ) : null}

          <dl className="wdetail__stats">
            <Fact label="Last success" value={relative(active.lastSuccessAt)} />
            <Fact
              label="Heartbeat"
              value={
                typeof active.heartbeatAgeSeconds === 'number'
                  ? `${active.heartbeatAgeSeconds}s ago`
                  : '—'
              }
            />
            <Fact label="State since" value={relative(active.stateSince)} />
            <Fact
              label="Automatic"
              value={active.automatic === true ? 'ON' : 'OFF'}
              tone={active.automatic === true ? 'info' : 'idle'}
            />
            <Fact label="Restarts" value={(active.restartCount ?? 0).toLocaleString()} />
            {detailMetrics(activeWorker, active.metrics).map((metric) => (
              <Fact key={metric.label} label={metric.label} value={metric.value} />
            ))}
          </dl>

          <WorkerConsole
            worker={activeWorker}
            displayName={active.name ?? activeWorker}
            state={(active.state ?? 'STOPPED').toUpperCase()}
            run={runs.items[0] ?? null}
            idleHint={nextPassHint(active)}
            lines={stream.lines}
            phase={stream.phase}
            detail={stream.detail}
            paused={stream.paused}
            pending={stream.pending}
            onPause={stream.togglePause}
            onClear={stream.clearView}
          />
          {/* No second history table here: the page's only history is the
              ACTIVITY section below, which the "View full history" control
              above jumps to. `runs` still feeds the console's run context. */}
        </div>
      )}
    </section>
  );
}
