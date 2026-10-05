import type { ReactNode } from 'react';
import { Badge } from '../../common/Badge/Badge';
import { Button } from '../../common/Button/Button';
import { EmptyState } from '../../common/EmptyState/EmptyState';
import { ErrorState } from '../../common/ErrorState/ErrorState';
import { Icon } from '../../common/Icon/Icon';
import { ListSkeleton } from '../../common/ListSkeleton/ListSkeleton';
import { Panel } from '../../common/Panel/Panel';
import { activityStatusMeta, formatDuration, listCounters, scriptLabel } from '../../../utils/adminScripts';
import { formatDateTime, formatRelative } from '../../../utils/format';
import type { AdminActivityItem, AdminScriptKey, AdminWorkerId } from '../../../types/admin.types';
import type { IconName } from '../../common/Icon/Icon';
import './ActivityFeed.scss';

/**
 * One ACTIVITY feed — the merged run history and recent activity.
 *
 * It replaces two sections that were showing the same rows twice. Every field
 * on a row is a stored one: the service name and icon are chosen from the
 * row's script key, the counters are the numbers the run itself recorded, and
 * the only action is "View logs", which opens the live console of that same
 * service. Historical rows deliberately have no Replay button.
 */

interface ActivityFeedProps {
  /** In-page anchor target of the console nav (`#activity`). */
  id?: string;
  /** Runs, newest first, appended page by page by `useActivity`. */
  items: AdminActivityItem[];
  totalCount: number | null;
  loading: boolean;
  loadingMore: boolean;
  error: string | null;
  hasMore: boolean;
  onLoadMore: () => void;
  onRetry: () => void;
  /** Opens the live console of the service a row belongs to. */
  onViewLogs: (worker: AdminWorkerId) => void;
}

/** Product names for the service-owned script keys (the API's own vocabulary). */
const SCRIPT_NAME: Record<string, string> = {
  imap_watcher: 'IMAP Watcher',
  jobs_sync: 'SuperSet Sync',
  offer_sync: 'Job Matching',
};

const SCRIPT_GLYPH: Record<string, IconName> = {
  imap_watcher: 'inbox',
  gmail_sync: 'inbox',
  jobs_sync: 'briefcase',
  offer_sync: 'users',
};

/** Which supervised service a stored script key belongs to (null = not one). */
const SCRIPT_SERVICE: Record<string, AdminWorkerId | undefined> = {
  imap_watcher: 'imap',
  gmail_sync: 'imap',
  jobs_sync: 'superset',
  offer_sync: 'matching',
};

function scriptName(script: AdminScriptKey | undefined): string {
  if (!script) return 'System';
  // Service-owned keys get product names; everything else (sign-ins, deletes,
  // the one-shot mailbox sync) keeps the label the console already defines.
  return SCRIPT_NAME[script] ?? scriptLabel(script);
}

function scriptGlyph(script: string | undefined): IconName {
  return (script && SCRIPT_GLYPH[script]) || 'terminal';
}

/**
 * One quiet metadata line: what the run measured, how long it took, and —
 * only for administrative actions — who issued it. Parts the row did not
 * record are dropped rather than filled in. The row's run id stays off the
 * line: it is a generated database key, not something a reader can act on,
 * and the "View logs" action already opens the matching console.
 */
function summaryLine(item: AdminActivityItem, service: AdminWorkerId | undefined): string | null {
  const parts: string[] = [];

  for (const counter of listCounters(item.counters, 2)) {
    parts.push(`${counter.value.toLocaleString()} ${counter.label}`);
  }
  if (typeof item.durationms === 'number') {
    const duration = formatDuration(item.durationms);
    if (duration) parts.push(duration);
  }
  if (!service && item.username?.trim()) parts.push(item.username.trim());

  return parts.length > 0 ? parts.join('  ·  ') : null;
}

function rowKey(item: AdminActivityItem, index: number): string {
  return item.id ?? `row-${index}`;
}

export function ActivityFeed({
  id,
  items,
  totalCount,
  loading,
  loadingMore,
  error,
  hasMore,
  onLoadMore,
  onRetry,
  onViewLogs,
}: ActivityFeedProps) {
  const meta = totalCount !== null ? `${totalCount.toLocaleString()} events` : undefined;

  let body: ReactNode;

  if (items.length === 0 && loading) {
    body = <ListSkeleton count={4} label="Loading activity" />;
  } else if (items.length === 0 && error) {
    body = <ErrorState title="Activity unavailable" message={error} onRetry={onRetry} />;
  } else if (items.length === 0) {
    body = (
      <EmptyState
        title="No activity yet"
        description="Service runs, starts and administrative actions recorded on this server appear here as they happen."
      />
    );
  } else {
    body = (
      <>
        {error ? (
          <p className="act__error" role="alert">
            <Icon name="alert-circle" size={15} />
            <span>{error}</span>
            <Button variant="soft" size="sm" onClick={onRetry}>
              Retry
            </Button>
          </p>
        ) : null}

        <ol className="act">
          {items.map((item, index) => {
            const status = activityStatusMeta(item.status);
            const when = item.finishedat ?? item.startedat ?? null;
            const service = SCRIPT_SERVICE[item.script ?? ''];
            const summary = summaryLine(item, service);

            return (
              <li className="act__row" key={rowKey(item, index)}>
                <span className={`act__icon act__icon--${status.tone}`} aria-hidden="true">
                  <Icon name={scriptGlyph(item.script)} size={15} />
                </span>

                <div className="act__body">
                  <div className="act__top">
                    <span className="act__name">{scriptName(item.script)}</span>
                    <Badge tone={status.tone} className="badge--pill">
                      {status.label}
                    </Badge>
                    <span className="act__when" title={formatDateTime(when)}>
                      {formatRelative(when) ?? (when ? formatDateTime(when) : '—')}
                    </span>
                  </div>

                  {item.message ? <p className="act__msg">{item.message}</p> : null}
                  {summary ? <p className="act__summary">{summary}</p> : null}
                </div>

                {service ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    icon="terminal"
                    className="act__view"
                    title={`Open the ${scriptName(item.script)} live console`}
                    ariaLabel={`View live logs of ${scriptName(item.script)}`}
                    onClick={() => onViewLogs(service)}
                  >
                    View logs
                  </Button>
                ) : null}
              </li>
            );
          })}
        </ol>

        <div className="act__foot">
          {hasMore ? (
            <Button variant="ghost" size="sm" loading={loadingMore} onClick={onLoadMore}>
              Load more
            </Button>
          ) : null}
          <span className="act__count">
            {items.length.toLocaleString()} of {totalCount !== null ? totalCount.toLocaleString() : '—'} shown
          </span>
        </div>
      </>
    );
  }

  return (
    <Panel className="activity" id={id} icon="clock" title="Activity" meta={meta}>
      {body}
    </Panel>
  );
}
