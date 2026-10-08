import type { ReactNode } from 'react';
import { EmptyState } from '../../common/EmptyState/EmptyState';
import { ErrorState } from '../../common/ErrorState/ErrorState';
import type { AnalyticsSectionState } from '../../../hooks/useAnalyticsSection';

interface SectionShellProps<T> {
  /** Panel heading. */
  title: string;
  /** Short supporting line — says what the number means, not how nice it looks. */
  description?: string;
  /** Right-aligned controls (metric switch, "View all", a live pill…). */
  action?: ReactNode;
  state: AnalyticsSectionState<T>;
  /** True once data exists but holds no rows — drives the empty state. */
  isEmpty?: (data: T) => boolean;
  emptyTitle?: string;
  emptyDescription?: string;
  /** Skeleton shown on first load. */
  skeleton: ReactNode;
  children: (data: T) => ReactNode;
}

/**
 * The four states every analytics panel must have, in one place.
 *
 * Loading → skeleton · error → title + Retry · empty → EmptyState · data → children.
 *
 * It exists because the dashboard runs one request per section: when GA4 fails
 * on (say) geography, ONLY that panel renders the error state and the retry
 * button, while the KPIs and the chart stay live. A failure must never blank
 * the whole screen.
 */
export function SectionShell<T>({
  title,
  description,
  action,
  state,
  isEmpty,
  emptyTitle = 'No analytics data for this period.',
  emptyDescription,
  skeleton,
  children,
}: SectionShellProps<T>) {
  return (
    <section className="ax-panel">
      <header className="ax-panel__head">
        <div className="ax-panel__titles">
          <h2 className="ax-panel__title">{title}</h2>
          {description ? <p className="ax-panel__desc">{description}</p> : null}
        </div>
        {action ? <div className="ax-panel__action">{action}</div> : null}
      </header>

      <div className="ax-panel__body">
        {state.error ? (
          <ErrorState title="Analytics could not be loaded." message={state.error} onRetry={state.reload} />
        ) : state.initialLoading ? (
          <div className="ax-panel__skeleton" aria-hidden="true">
            {skeleton}
          </div>
        ) : state.data === null ? (
          <EmptyState title="No analytics data for this period." description={emptyDescription} />
        ) : isEmpty?.(state.data) ? (
          <EmptyState title={emptyTitle} description={emptyDescription} />
        ) : (
          children(state.data)
        )}
      </div>
    </section>
  );
}
