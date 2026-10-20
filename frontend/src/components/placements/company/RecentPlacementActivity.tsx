import { useMemo } from 'react';
import { Icon } from '../../common/Icon/Icon';
import { Skeleton } from '../../common/Skeleton/Skeleton';
import { StateShell } from '../../common/StateShell/StateShell';
import { Card } from '../../ui/Card/Card';
import type { PlacedStudent } from '../../../types/dashboard.types';
import { SectionHead } from './SectionHead';
import { activityRows } from './companyView';
import './CompanyTables.scss';

/** Rows before "View all activity" — enough to read, never a full dump. */
const PREVIEW_ROWS = 10;

interface RecentPlacementActivityProps {
  students: PlacedStudent[];
  loading: boolean;
  error: string | null;
  /** Some jobs failed — the preview is a subset, and says so. */
  partial: boolean;
  onViewAll: () => void;
  /** Resolved role -> CTC, shared with the roles table (see `ctcByRole`). */
  ctcByRole?: Map<string, number> | null;
}

/**
 * RECENT PLACEMENT ACTIVITY — the last offers, as a table.
 *
 * Replaces the old "open a dialog per job" interaction: the drill-down is
 * still one click away (`View all activity`), but the page answers "who was
 * placed recently" without opening anything.
 *
 * The DATE & TIME column carries the time the OFFER EMAIL arrived, because
 * that is the only timestamp in this feed that varies — `placedat` is the
 * sync stamp and every row in the corpus shares it. The footnote says so,
 * so a reader never has to guess which clock they are looking at.
 */
export function RecentPlacementActivity({
  students,
  loading,
  error,
  partial,
  onViewAll,
  ctcByRole,
}: RecentPlacementActivityProps) {
  const rows = useMemo(() => activityRows(students, PREVIEW_ROWS, ctcByRole), [students, ctcByRole]);

  const body = (() => {
    if (loading) {
      return (
        <div className="co-tablewrap">
          <table className="co-table co-table--activity" aria-busy="true">
            <caption className="sr-only">Loading recent placement activity</caption>
            <tbody>
              {[0, 1, 2, 3].map((row) => (
                <tr key={row}>
                  {[0, 1, 2, 3, 4, 5].map((cell) => (
                    <td key={cell}>
                      <Skeleton width={cell % 3 === 0 ? 'md' : 'sm'} height="sm" />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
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

    if (students.length === 0) {
      return (
        <StateShell
          className="co-empty"
          icon="clock"
          title="No placement records available yet"
          description="Recent offers and student placements for this company will appear here."
        />
      );
    }

    return (
      <div className="co-tablewrap">
        <table className="co-table co-table--activity">
          <caption className="sr-only">Recent placement activity for this company</caption>
          <thead>
            <tr>
              <th scope="col">Date &amp; time</th>
              <th scope="col">Student</th>
              <th scope="col">Branch</th>
              <th scope="col">Role</th>
              <th scope="col" className="is-num">
                CTC
              </th>
              <th scope="col">Campus</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td className="is-date">{row.at}</td>
                <td>
                  <span className="co-activity__student">
                    <span className="co-activity__name">{row.name}</span>
                    <span className="co-activity__roll">{row.rollno || '—'}</span>
                  </span>
                </td>
                <td>
                  <span className="co-activity__tag">{row.branch}</span>
                </td>
                <td className="co-table__role">{row.role}</td>
                <td className="is-num co-activity__ctc">{row.ctc}</td>
                <td className="is-date">{row.campus}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  })();

  return (
    <section className="co-section" aria-labelledby="co-activity-title">
      <SectionHead
        eyebrow="Placement activity"
        title="Recent placement activity"
        id="co-activity-title"
        sub="Latest offers and student placements for this company."
      />

      <Card as="section" className="co-tablecard co-activity" ariaLabel="Recent placement activity">
        {body}

        {!loading && !error && students.length > 0 ? (
          <div className="co-activity__foot">
            <p className="co-activity__note">
              Showing the {rows.length} most recent of {students.length.toLocaleString('en-IN')} records
              {partial ? ' — some job postings could not be read.' : '.'} Rows are ordered by the time the offer
              email arrived.
            </p>
            <button type="button" className="co-activity__more" onClick={onViewAll}>
              View all activity
              <Icon name="chevron-right" size={15} />
            </button>
          </div>
        ) : null}
      </Card>
    </section>
  );
}
