import { useMemo, useState } from 'react';
import { Icon } from '../../common/Icon/Icon';
import { Skeleton } from '../../common/Skeleton/Skeleton';
import { StateShell } from '../../common/StateShell/StateShell';
import { Card } from '../../ui/Card/Card';
import type { PlacedStudent } from '../../../types/dashboard.types';
import { ColumnChart } from './ColumnChart';
import { SectionHead } from './SectionHead';
import { PERIOD_LABEL, buildTimeline, bucketTooltip, type TimelinePeriod } from './companyView';
import './PlacementTimeline.scss';

interface PlacementTimelineProps {
  students: PlacedStudent[];
  loading: boolean;
  error: string | null;
  /** Some jobs failed — the chart is a subset of the company's offers. */
  partial: boolean;
}

const PERIODS: TimelinePeriod[] = ['all', '90', '30'];

/**
 * PLACEMENT TIMELINE — offer activity over time, bucketed to fit the span.
 *
 * The period selector is REAL: it filters the roster before bucketing, so
 * "Last 30 days" genuinely drops older offers and the empty state below is
 * what you get when the window holds nothing. Nothing here filters for show.
 *
 * The date is the offer e-mail's arrival (`offerreceivedat`), not `placedat`:
 * every row in the corpus shares one sync timestamp, so bucketing by it would
 * draw a single bar for the entire company.
 */
export function PlacementTimeline({ students, loading, error, partial }: PlacementTimelineProps) {
  const [period, setPeriod] = useState<TimelinePeriod>('all');

  const timeline = useMemo(
    () => buildTimeline(students, period, new Date()),
    [students, period],
  );

  const rows = timeline.buckets.map((bucket) => ({
    label: bucket.label,
    value: bucket.students,
    tooltip: bucketTooltip(bucket, timeline.granularity),
  }));

  const emptyBecauseNothing = !loading && !error && students.length === 0;
  const bucketWord =
    timeline.granularity === 'day' ? 'days' : timeline.granularity === 'week' ? 'weeks' : 'months';

  const action = (
    <label className="co-period">
      <span className="sr-only">Timeline period</span>
      <Icon name="calendar" size={14} />
      <select value={period} onChange={(event) => setPeriod(event.target.value as TimelinePeriod)}>
        {PERIODS.map((value) => (
          <option key={value} value={value}>
            {PERIOD_LABEL[value]}
          </option>
        ))}
      </select>
      <Icon name="chevron-down" size={14} className="co-period__caret" />
    </label>
  );

  const body = (() => {
    if (loading) {
      return (
        <div className="co-timeline__loading" role="status">
          <span className="sr-only">Loading placement activity…</span>
          <Skeleton width="full" height="xl" shape="rect" />
        </div>
      );
    }
    if (error) {
      return (
        <StateShell
          className="co-empty"
          tone="danger"
          role="alert"
          icon="alert-circle"
          title="Could not load placement activity"
          description={error}
        />
      );
    }
    if (emptyBecauseNothing) {
      return (
        <StateShell
          className="co-empty"
          icon="clock"
          title="No placement activity recorded"
          description="No placement activity recorded for this period."
        />
      );
    }
    if (timeline.buckets.length === 0) {
      return (
        <StateShell
          className="co-empty"
          icon="clock"
          title="Nothing in this window"
          description={`No placement activity recorded for “${PERIOD_LABEL[period]}”. Switch the period to see earlier offers.`}
        />
      );
    }
    return (
      <ColumnChart
        rows={rows}
        variant="timeline"
        showValues={timeline.buckets.length <= 14}
        ariaLabel={`Placement activity by ${bucketWord}: ${rows
          .map((row) => `${row.label} ${row.value}`)
          .join(', ')}`}
      />
    );
  })();

  return (
    <section className="co-section" aria-labelledby="co-timeline-title">
      <SectionHead
        eyebrow="Timeline"
        title="Placement timeline"
        id="co-timeline-title"
        action={action}
        sub={
          timeline.total > 0
            ? `${timeline.total.toLocaleString('en-IN')} offer${timeline.total === 1 ? '' : 's'} across ${
                timeline.buckets.length
              } ${bucketWord}${timeline.excluded > 0 ? ` · ${timeline.excluded} outside this window` : ''}${
                partial ? ' · some postings could not be read' : ''
              }.`
            : undefined
        }
      />

      <Card as="section" className="co-tablecard co-timeline" ariaLabel="Placement timeline">
        {body}
      </Card>
    </section>
  );
}
