import { Skeleton } from '../../common/Skeleton/Skeleton';
import type { AnalyticsOverview } from '../../../types/analytics.types';
import type { AnalyticsSectionState } from '../../../hooks/useAnalyticsSection';
import { formatDelta, formatMetric } from './format';

/**
 * The KPI strip: Active Users · Users · Sessions · Page Views · Engagement Rate
 * · Avg Engagement Time.
 *
 * Two rules this component enforces on purpose:
 *
 *   1. The value shown is exactly what GA4 returned, formatted with the
 *      server's own `format` tag. Nothing is rounded up into a prettier number.
 *   2. The comparison line only renders when GA4 actually gave a previous
 *      period. When `delta` is missing the card says "No previous period to
 *      compare against" — it does NOT fall back to a fabricated "+0%".
 *
 * All six cards render even while values are 0; a zero is a measurement.
 */
export function KpiGrid({ state }: { state: AnalyticsSectionState<AnalyticsOverview> }) {
  if (state.error) {
    return (
      <div className="ax-kpis ax-kpis--error" role="alert">
        <p className="ax-kpis__msg">Analytics could not be loaded.</p>
        <button type="button" className="ax-retry" onClick={state.reload}>
          Retry
        </button>
      </div>
    );
  }

  if (state.initialLoading) {
    return (
      <div className="ax-kpis" aria-hidden="true">
        {Array.from({ length: 6 }, (_, index) => (
          <div className="ax-kpi ax-kpi--skeleton" key={index}>
            <Skeleton width="sm" height="xs" className="ax-kpi__eyebrow-skel" />
            <Skeleton width="md" height="lg" />
            <Skeleton width="sm" height="xs" />
          </div>
        ))}
      </div>
    );
  }

  const kpis = state.data?.kpis ?? [];

  if (state.data?.enabled === false || kpis.length === 0) {
    return (
      <div className="ax-kpis ax-kpis--error">
        <p className="ax-kpis__msg">
          {state.data?.enabled === false
            ? 'Analytics is not connected to this deployment yet.'
            : 'No analytics data for this period.'}
        </p>
        <button type="button" className="ax-retry" onClick={state.reload}>
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="ax-kpis">
      {kpis.map((kpi) => {
        const delta = formatDelta(kpi.delta);
        return (
          <article className="ax-kpi" key={kpi.key} title={`${kpi.label} — as reported by Google Analytics 4`}>
            <p className="ax-kpi__eyebrow">{kpi.label}</p>
            <p className="ax-kpi__value">{formatMetric(kpi.value, kpi.format)}</p>
            <p className={`ax-kpi__delta ax-kpi__delta--${delta.direction}`}>
              {delta.available ? (
                <>
                  <span className="ax-kpi__deltaValue">{delta.text}</span>
                  <span className="ax-kpi__deltaCtx">vs previous period</span>
                </>
              ) : (
                <span className="ax-kpi__deltaCtx ax-kpi__deltaCtx--muted">
                  {/* Two genuinely different situations that both suppress the
                      delta, and they must not be described the same way:
                      no `previous` at all (GA4 gave no comparison row) vs a
                      previous period that really measured 0 — in which case a
                      % change is undefined, not absent. */}
                  {kpi.previous === undefined || kpi.previous === null
                    ? 'No previous period to compare against'
                    : 'Previous period was 0 — no % change'}
                </span>
              )}
            </p>
          </article>
        );
      })}
    </div>
  );
}
