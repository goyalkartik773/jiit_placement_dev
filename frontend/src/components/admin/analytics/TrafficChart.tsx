import { useMemo, useState, type MouseEvent, type RefObject } from 'react';
import {
  areaPath,
  labelStride,
  linePath,
  niceCeil,
  ticksUpTo,
  useMeasuredWidth,
  type Point,
} from '../../../pages/Analytics/chartUtils';
import { SectionShell } from './SectionShell';
import type { AnalyticsSectionState } from '../../../hooks/useAnalyticsSection';
import type { AnalyticsTimeseries, TrafficMetric } from '../../../types/analytics.types';
import { TRAFFIC_METRICS } from '../../../types/analytics.types';
import { formatCount, shortDate } from './format';

/**
 * Traffic Overview — the dashboard's main chart.
 *
 * Drawn at 1:1 device pixels (measured, not `viewBox`-scaled) so axis text stays
 * legible on a phone instead of shrinking with the SVG. The maths come from the
 * existing placement-analytics `chartUtils`, so grid, tick and axis conventions
 * are identical across both screens — one chart language, not two.
 *
 * The metric switcher drives one server request per metric; switching re-issues
 * the request rather than rescaling a series we never received.
 */

const PAD = { top: 18, right: 18, bottom: 34, left: 54 };
const HEIGHT = 300;
const MIN_WIDTH = 560;

interface TrafficChartProps {
  state: AnalyticsSectionState<AnalyticsTimeseries>;
  metric: TrafficMetric;
  onMetricChange: (metric: TrafficMetric) => void;
}

export function TrafficChart({ state, metric, onMetricChange }: TrafficChartProps) {
  return (
    <SectionShell<AnalyticsTimeseries>
      title="Traffic Overview"
      description={`Daily ${TRAFFIC_METRICS.find((m) => m.id === metric)?.label ?? 'value'}, as reported by Google Analytics 4.`}
      action={
        <div className="ax-metricswitch" role="group" aria-label="Chart metric">
          {TRAFFIC_METRICS.map((option) => (
            <button
              key={option.id}
              type="button"
              className={`ax-metricswitch__btn${option.id === metric ? ' is-active' : ''}`}
              aria-pressed={option.id === metric}
              onClick={() => onMetricChange(option.id)}
            >
              {option.label}
            </button>
          ))}
        </div>
      }
      state={state}
      isEmpty={(data) => (data.points?.length ?? 0) === 0}
      emptyTitle="No analytics data for this period."
      emptyDescription="Google Analytics 4 returned no days in this window — there is genuinely nothing to plot."
      skeleton={
        <>
          <div className="ax-chartSkel" />
          <div className="ax-chartSkel__axis">
            <span />
            <span />
            <span />
            <span />
            <span />
          </div>
        </>
      }
    >
      {(data) => <TrafficChartPlot data={data} />}
    </SectionShell>
  );
}

function TrafficChartPlot({ data }: { data: AnalyticsTimeseries }) {
  // Measured here (not above) so the ResizeObserver is watching an element that
  // exists for the whole life of the plot; the wrapper lives in SectionShell's
  // data branch and would otherwise mount after the effect had already run.
  const [ref, width] = useMeasuredWidth(MIN_WIDTH);
  const [hover, setHover] = useState<number | null>(null);

  const points = useMemo(() => data.points ?? [], [data.points]);

  const geometry = useMemo(() => {
    const plotW = Math.max(1, width - PAD.left - PAD.right);
    const plotH = HEIGHT - PAD.top - PAD.bottom;
    const peak = points.reduce((max, point) => (point.value > max ? point.value : max), 0);
    // A period where GA4 reported 0 everywhere would otherwise collapse the
    // domain to 1 and label the grid 0 / 0 / 1 / 1 / 1. Give it a floor so a
    // zero day still reads as a real, evenly-ticked axis.
    const domainTop = peak > 0 ? niceCeil(peak, 4) : 4;

    const coordinates: Point[] = points.map((point, index) => ({
      x: points.length === 1 ? PAD.left + plotW / 2 : PAD.left + (index / (points.length - 1)) * plotW,
      y: PAD.top + plotH - (domainTop === 0 ? 0 : (point.value / domainTop) * plotH),
    }));

    return { plotW, plotH, domainTop, ticks: ticksUpTo(domainTop, 4), coordinates };
  }, [points, width]);

  const { plotW, plotH, domainTop, ticks, coordinates } = geometry;
  const baselineY = PAD.top + plotH;
  const stride = labelStride(points.length, Math.max(2, Math.floor(plotW / 76)));
  const peakValue = points.reduce((max, point) => (point.value > max ? point.value : max), 0);
  const metricLabel = data.metricLabel ?? 'Value';
  const ariaLabel = `${metricLabel} per day for the selected period. Peak ${formatCount(peakValue)}.`;

  const activeIndex = hover !== null && hover >= 0 && hover < points.length ? hover : null;
  const activePoint = activeIndex !== null ? coordinates[activeIndex] : undefined;
  const activeData = activeIndex !== null ? points[activeIndex] : undefined;

  const handleMove = (event: MouseEvent<SVGSVGElement>) => {
    if (points.length === 0) return;
    const bounds = event.currentTarget.getBoundingClientRect();
    const ratio = (event.clientX - bounds.left - PAD.left) / Math.max(1, plotW);
    const index = Math.round(ratio * (points.length - 1));
    setHover(Math.min(points.length - 1, Math.max(0, index)));
  };

  return (
    <div className="ax-chart" ref={ref as RefObject<HTMLDivElement>}>
      <div className="ax-chart__scroll">
        <svg
          className="ax-chart__svg"
          width={width}
          height={HEIGHT}
          viewBox={`0 0 ${width} ${HEIGHT}`}
          role="img"
          aria-label={ariaLabel}
          onMouseMove={handleMove}
          onMouseLeave={() => setHover(null)}
        >
          {ticks.map((tick) => {
            const y = PAD.top + plotH - (domainTop === 0 ? 0 : (tick / domainTop) * plotH);
            return (
              <g key={tick}>
                <line className="ax-chart__grid" x1={PAD.left} y1={y} x2={width - PAD.right} y2={y} />
                <text className="ax-chart__ytick" x={PAD.left - 10} y={y + 4} textAnchor="end">
                  {formatCount(tick)}
                </text>
              </g>
            );
          })}

          {points.map((point, index) =>
            index % stride === 0 || index === points.length - 1 ? (
              <text
                key={point.date}
                className="ax-chart__xtick"
                x={coordinates[index].x}
                y={HEIGHT - 10}
                textAnchor={index === 0 ? 'start' : index === points.length - 1 ? 'end' : 'middle'}
              >
                {shortDate(point.date)}
              </text>
            ) : null,
          )}

          <path className="ax-chart__area" d={areaPath(coordinates, baselineY)} />
          <path className="ax-chart__line" d={linePath(coordinates)} />

          {activePoint && activeData ? (
            <g>
              <line className="ax-chart__cross" x1={activePoint.x} y1={PAD.top} x2={activePoint.x} y2={baselineY} />
              <circle className="ax-chart__dot" cx={activePoint.x} cy={activePoint.y} r={4.5} />
            </g>
          ) : null}
        </svg>

        {/* HTML tooltip — real text, selectable, and it scales with the UI font. */}
        {activePoint && activeData ? (
          <div
            className="ax-tooltip"
            style={{
              left: Math.min(Math.max(activePoint.x, 74), Math.max(74, width - 74)),
              top: Math.max(activePoint.y - 6, 2),
            }}
          >
            <span className="ax-tooltip__date">{shortDate(activeData.date)}</span>
            <span className="ax-tooltip__value">
              {formatCount(activeData.value)} <em>{metricLabel}</em>
            </span>
          </div>
        ) : null}
      </div>

      {/* Text equivalent — the SVG alone is not readable by assistive tech. */}
      <table className="ax-sr-only">
        <caption>{ariaLabel}</caption>
        <thead>
          <tr>
            <th scope="col">Date</th>
            <th scope="col">{metricLabel}</th>
          </tr>
        </thead>
        <tbody>
          {points.map((point) => (
            <tr key={point.date}>
              <td>{point.date}</td>
              <td>{formatCount(point.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
