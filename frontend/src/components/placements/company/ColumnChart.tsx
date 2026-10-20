import type { CSSProperties } from 'react';
import { labelStride, useMeasuredWidth } from '../../../pages/Analytics/chartUtils';
import { countScale } from './chartScale';
import './CompanyCharts.scss';

export interface ColumnDatum {
  label: string;
  value: number;
  /** Richer hover text than "label: value" (a date range, a unit). */
  tooltip?: string;
}

interface ColumnChartProps {
  rows: ColumnDatum[];
  /** The whole chart in one sentence — `role="img"` label. */
  ariaLabel: string;
  /** Print the value above every bar. Off for dense buckets (a timeline). */
  showValues?: boolean;
  /** `bars` = wide report columns, `timeline` = thin activity bars. */
  variant?: 'bars' | 'timeline';
  /** Axis labels the container cannot fit are dropped to every n-th one. */
  maxLabels?: number;
}

/**
 * The column chart both analytics on this page are drawn with.
 *
 * Drawn as layout, not SVG: the axis carries real prose ("Specialist
 * Programmer - L1", "15 Sep 2026 – 21 Sep 2026") and prose needs to WRAP.
 * An SVG `<text>` cannot, so either the labels get abbreviated into nonsense
 * or the chart gets a fixed width and starts scrolling. Flex columns wrap
 * naturally, reflow at every breakpoint and need no measurement pass.
 *
 * The plot keeps 22px of headroom above the tallest grid line so a value
 * label can never be clipped by the top of the card.
 */
export function ColumnChart({
  rows,
  ariaLabel,
  showValues = true,
  variant = 'bars',
  maxLabels = 8,
}: ColumnChartProps) {
  const [ref, width] = useMeasuredWidth(280);
  const peak = Math.max(0, ...rows.map((row) => row.value));
  const scale = countScale(peak);
  const stride = labelStride(rows.length, Math.max(3, Math.floor(width / 78)));
  // The buckets that carry a label. The bars variant keeps an (empty) cell
  // for every bucket so its flex row stays registered with the plot; the
  // timeline variant renders only these, absolutely positioned.
  const labelled = rows.map((_, index) => index).filter((index) => index % stride === 0 || rows.length === 1);
  // One bucket's width inside the plot (flex children with gaps), as calc()
  // against the chart box — the timeline's anchored labels mirror this so
  // each label sits exactly on its own bar.
  const bucketWidth = `(100% - var(--co-gutter) - ${rows.length - 1} * var(--co-gap)) / ${rows.length}`;

  return (
    <div
      className={`co-colchart co-colchart--${variant}`}
      role="img"
      aria-label={ariaLabel}
      ref={ref}
      data-buckets={rows.length}
      data-max-labels={maxLabels}
    >
      <div className="co-colchart__plot">
        <div className="co-colchart__area">
          <div className="co-colchart__grid" aria-hidden="true">
            {scale.ticks.map((tick) => (
              <span className="co-colchart__line" key={tick} style={{ bottom: `${(tick / scale.max) * 100}%` }}>
                <span className="co-colchart__tick">{tick}</span>
              </span>
            ))}
          </div>

          {rows.map((row, index) => (
            <div
              className="co-colchart__col"
              key={`${row.label}-${index}`}
              title={row.tooltip ?? `${row.label}: ${row.value}`}
              style={{ '--h': `${(row.value / scale.max) * 100}%` } as CSSProperties}
            >
              {showValues ? <span className="co-colchart__value">{row.value}</span> : null}
              <span className="co-colchart__bar" />
            </div>
          ))}
        </div>
      </div>

      <div className="co-colchart__labels" aria-hidden="true">
        {variant === 'timeline'
          ? // Word-aware axis: each shown label owns its own absolute box on
            // its bucket's centre (first/last anchored to the plot ends) and
            // splits day/month explicitly. A bucket-wide cell — 14px on a
            // phone — made break-word shatter "22 Jun" into stacked single
            // characters and the 2-line clamp eat the month, while the
            // 4-character house style "Sept" overran even the 22px desktop
            // cell ("14 Se…") beside neighbours that happened to fit.
            labelled.map((index) => {
              const row = rows[index];
              const isStart = index === labelled[0];
              const isEnd = index === labelled[labelled.length - 1];
              const space = row.label.indexOf(' ');
              const left = isStart
                ? 'var(--co-gutter)'
                : isEnd
                  ? 'calc(100% - var(--co-gutter))'
                  : `calc(var(--co-gutter) + ${index} * (${bucketWidth} + var(--co-gap)) + ${bucketWidth} / 2)`;
              return (
                <span
                  className="co-colchart__label co-colchart__label--anchored"
                  data-edge={isStart ? 'start' : isEnd ? 'end' : undefined}
                  key={`${row.label}-label-${index}`}
                  style={{ left }}
                >
                  {space === -1 ? (
                    row.label
                  ) : (
                    <>
                      {row.label.slice(0, space)}
                      <br />
                      {row.label.slice(space + 1)}
                    </>
                  )}
                </span>
              );
            })
          : rows.map((row, index) => (
              <span className="co-colchart__label" key={`${row.label}-label-${index}`}>
                {index % stride === 0 || rows.length === 1 ? row.label : ''}
              </span>
            ))}
      </div>
    </div>
  );
}
