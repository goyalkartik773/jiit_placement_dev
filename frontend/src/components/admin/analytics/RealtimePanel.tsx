import { Skeleton } from '../../common/Skeleton/Skeleton';
import { SectionShell } from './SectionShell';
import type { AnalyticsSectionState } from '../../../hooks/useAnalyticsSection';
import type { AnalyticsRealtime, AnalyticsRealtimeEntry } from '../../../types/analytics.types';
import { formatCount, formatTimestamp } from './format';

/**
 * Live Activity.
 *
 * Wording here is deliberately fixed and honest. GA4's realtime report is a
 * trailing 30-minute window of active users — it is NOT socket-level presence,
 * so this panel must never say "currently connected" or "online now". The copy
 * is taken from the server's own `label` when present, so backend and UI can
 * never drift apart on what "live" means.
 *
 * It breaks the window down by country and device, not by page: the GA4
 * realtime schema simply has no `pagePath` dimension (the API answers
 * "Field pagePath is not a valid dimension"), so a live "what is being read
 * right now" list would have to be fabricated. It is omitted instead.
 *
 * The value also carries the moment it was fetched (`generatedAt`), because a
 * realtime number without a timestamp is indistinguishable from a stale one.
 */
export function RealtimePanel({ state }: { state: AnalyticsSectionState<AnalyticsRealtime> }) {
  const windowMinutes = state.data?.windowMinutes ?? 30;
  const heading = state.data?.label ?? `Users active in the last ${windowMinutes} minutes`;

  return (
    <SectionShell<AnalyticsRealtime>
      title="Live Activity"
      description={`Trailing ${windowMinutes}-minute window reported by Google Analytics 4 realtime.`}
      action={
        <span className="ax-livepill">
          <i className="ax-livepill__dot" />
          Realtime
        </span>
      }
      state={state}
      isEmpty={(data) => data.activeUsers === undefined || data.activeUsers === null}
      emptyTitle="No realtime activity reported."
      emptyDescription="Nobody has opened the site in the trailing window, or realtime has not received a hit yet."
      skeleton={
        <>
          <div className="ax-rt__skeletonValue">
            <Skeleton width="md" height="lg" />
          </div>
          <div className="ax-rt__rows ax-rt__rows--skeleton">
            <Skeleton width="full" height="sm" />
            <Skeleton width="full" height="sm" />
            <Skeleton width="full" height="sm" />
          </div>
        </>
      }
    >
      {(data) => (
        <div className="ax-rt">
          <div className="ax-rt__value">
            <span className="ax-rt__number">{formatCount(data.activeUsers)}</span>
            <span className="ax-rt__label">{heading}</span>
          </div>

          <p className="ax-rt__secondary">
            <strong>{formatCount(data.screenPageViews)}</strong> page views in the same window
          </p>

          <p className="ax-rt__stamp">Data received {formatTimestamp(data.generatedAt)}</p>

          <RealtimeList title="Where from" entries={data.countries} unitLabel="users" />
          <RealtimeList title="On what" entries={data.devices} unitLabel="users" />
        </div>
      )}
    </SectionShell>
  );
}

function RealtimeList({
  title,
  entries,
  unitLabel,
}: {
  title: string;
  entries?: AnalyticsRealtimeEntry[];
  unitLabel: string;
}) {
  const rows = entries ?? [];

  if (rows.length === 0) return null;

  return (
    <div className="ax-rt__group">
      <p className="ax-rt__groupTitle">{title}</p>
      <ul className="ax-rt__rows">
        {rows.map((entry) => (
          <li className="ax-rt__row" key={entry.key} title={`${entry.label} — ${formatCount(entry.users)} ${unitLabel}`}>
            <span className="ax-rt__path">{entry.label}</span>
            <span className="ax-rt__count">{formatCount(entry.users)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
