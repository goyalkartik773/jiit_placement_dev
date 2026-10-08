import { Skeleton } from '../../common/Skeleton/Skeleton';
import { SectionShell } from './SectionShell';
import type { AnalyticsSectionState } from '../../../hooks/useAnalyticsSection';
import type { AnalyticsRealtime } from '../../../types/analytics.types';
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
      action={<span className="ax-livepill"><i className="ax-livepill__dot" />Realtime</span>}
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

          <p className="ax-rt__stamp">Data received {formatTimestamp(data.generatedAt)}</p>

          {(data.pages?.length ?? 0) > 0 ? (
            <ul className="ax-rt__rows">
              {data.pages!.map((page) => (
                <li className="ax-rt__row" key={page.path}>
                  <span className="ax-rt__path" title={page.path}>
                    {page.path}
                  </span>
                  <span className="ax-rt__count">{formatCount(page.views ?? page.users)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="ax-rt__none">No page activity inside this window.</p>
          )}
        </div>
      )}
    </SectionShell>
  );
}
