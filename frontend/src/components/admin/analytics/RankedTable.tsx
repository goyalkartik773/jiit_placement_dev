import type { ReactNode } from 'react';
import { Skeleton } from '../../common/Skeleton/Skeleton';
import { SectionShell } from './SectionShell';
import type { AnalyticsSectionState } from '../../../hooks/useAnalyticsSection';
import type { AnalyticsBreakdown, AnalyticsRow } from '../../../types/analytics.types';
import { EM_DASH } from './format';

/** One column of a ranked breakdown. `value` returning null renders "—". */
export interface RankedColumn {
  id: string;
  label: string;
  align?: 'start' | 'end';
  /** Optional footnote rendered under the header. */
  hint?: string;
  value: (row: AnalyticsRow) => string | null;
}

interface RankedTableProps {
  title: string;
  description?: string;
  action?: ReactNode;
  state: AnalyticsSectionState<AnalyticsBreakdown>;
  columns: RankedColumn[];
  /** First column is the row identity; it gets the share bar. */
  labelHeader: string;
  emptyTitle?: string;
  emptyDescription?: string;
}

/**
 * The shared ranked table behind Pages · Sources · Devices · Geography · Events.
 *
 * One component so all five sections behave identically: same skeleton, same
 * empty state, same per-section Retry, same bar visualisation of `share`.
 * Columns are supplied as functions that return `string | null` — a null means
 * "GA4 did not report this for this dimension" and renders an em dash rather
 * than a misleading `0`.
 *
 * On a phone the table folds into stacked cards via `data-label`, so the panel
 * never forces the page to scroll sideways.
 */
export function RankedTable({
  title,
  description,
  action,
  state,
  columns,
  labelHeader,
  emptyTitle,
  emptyDescription,
}: RankedTableProps) {
  return (
    <SectionShell<AnalyticsBreakdown>
      title={title}
      description={description}
      action={action}
      state={state}
      isEmpty={(data) => (data.rows?.length ?? 0) === 0}
      emptyTitle={emptyTitle}
      emptyDescription={emptyDescription}
      skeleton={
        <div className="ax-tableSkel">
          {Array.from({ length: 5 }, (_, index) => (
            <div className="ax-tableSkel__row" key={index}>
              <Skeleton width="lg" height="sm" />
              <Skeleton width="xs" height="sm" />
              <Skeleton width="xs" height="sm" />
            </div>
          ))}
        </div>
      }
    >
      {(data) => (
        <div className="ax-table">
          <table className="ax-table__el">
            <caption className="ax-sr-only">{title}</caption>
            <thead>
              <tr>
                <th scope="col">{labelHeader}</th>
                {columns.map((column) => (
                  <th
                    key={column.id}
                    scope="col"
                    className={column.align === 'start' ? 'is-start' : 'is-end'}
                    title={column.hint}
                  >
                    {column.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.rows!.map((row) => (
                <tr key={row.key}>
                    <th scope="row" className="ax-table__label" data-label={labelHeader}>
                      <span className="ax-table__labelText" title={row.key}>
                        {row.label}
                      </span>
                      {row.share !== null && row.share !== undefined ? (
                        <span className="ax-table__bar" aria-hidden="true">
                          <span className="ax-table__barFill" style={{ width: `${Math.min(100, row.share * 100)}%` }} />
                        </span>
                      ) : null}
                    </th>
                    {columns.map((column) => {
                      const value = column.value(row);
                      return (
                        <td
                          key={column.id}
                          className={column.align === 'start' ? 'is-start' : 'is-end'}
                          data-label={column.label}
                        >
                          {value ?? EM_DASH}
                        </td>
                      );
                    })}
                </tr>
              ))}
            </tbody>
          </table>

          {columns.some((column) => column.id === 'share') ? (
            <p className="ax-table__foot">
              Share is this row&apos;s portion of the total across the rows shown.
            </p>
          ) : null}
        </div>
      )}
    </SectionShell>
  );
}
