import { useMemo } from 'react';
import { Skeleton } from '../../common/Skeleton/Skeleton';
import { StateShell } from '../../common/StateShell/StateShell';
import { Card } from '../../ui/Card/Card';
import type { CompanyRow, PlacedStudent } from '../../../types/dashboard.types';
import { formatDate, formatLpa } from '../../../utils/format';
import { roleKey } from '../../../utils/packageInfo';
import { SectionHead } from './SectionHead';
import { lastOfferByRole, lastOfferFor, rankedRoles, ctcByRole, shareOf } from './companyView';
import './CompanyTables.scss';

/** Stable empty array so the offer-date memo does not re-run every render. */
const EMPTY_ROSTER: PlacedStudent[] = [];

interface RolesTableProps {
  row: CompanyRow;
  /** The company's roster — only read for each role's latest offer date. */
  students: PlacedStudent[];
  /** Roster still in flight: the date column shows a skeleton, not a dash. */
  studentsLoading: boolean;
}

/**
 * ROLES OFFERED — a table, never a card grid.
 *
 * Columns: ROLE / CTC / PLACED / LAST OFFER. There is deliberately no STATUS
 * column: `roles[]` is aggregated across the company's jobs, so a per-role
 * status would have to be guessed from a job-title substring match, and a
 * guessed status on a placement record is worse than an absent one.
 *
 * LAST OFFER is resolved from the roster by the canonical role level, so a
 * role no student was ever matched to prints an em dash instead of borrowing
 * a sibling row's date.
 */
export function RolesTable({ row, students, studentsLoading }: RolesTableProps) {
  const roles = useMemo(() => rankedRoles(row), [row]);
  // One resolution of "what is this seat worth", shared with the student
  // drill-down so the two can never print different figures.
  const ctcs = useMemo(() => ctcByRole(row), [row]);
  // While the roster is in flight the previous company's dates must not leak
  // into this row: read an empty array and show a skeleton instead of a dash.
  const offerSource = studentsLoading ? EMPTY_ROSTER : students;
  const lastOffer = useMemo(() => lastOfferByRole(offerSource), [offerSource]);
  const placed = row.placedstudents;

  return (
    <section className="co-section" aria-labelledby="co-roles-title">
      <SectionHead
        eyebrow="Roles"
        title="Roles offered"
        id="co-roles-title"
        sub={
          roles.length > 0
            ? `${roles.length} role level${roles.length === 1 ? '' : 's'}, ranked by students placed.`
            : undefined
        }
      />

      <Card as="section" className="co-tablecard" ariaLabel="Roles offered">
        {roles.length === 0 ? (
          <StateShell
            className="co-empty"
            icon="tag"
            title="No roles mapped yet"
            description="Role levels appear here as soon as an offer student is matched to this company."
          />
        ) : (
          <div className="co-tablewrap">
            <table className="co-table co-table--roles">
              <caption className="sr-only">Roles offered by {row.company}</caption>
              <thead>
                <tr>
                  <th scope="col">Role</th>
                  <th scope="col" className="is-num">
                    CTC
                  </th>
                  <th scope="col" className="is-num">
                    Placed
                  </th>
                  <th scope="col" className="is-date">
                    Last offer
                  </th>
                </tr>
              </thead>
              <tbody>
                {roles.map((role) => {
                  const rupees = ctcs.get(roleKey(role.role)) ?? null;
                  const ctc = rupees && rupees > 0 ? formatLpa(rupees) : null;
                  const at = lastOfferFor(lastOffer, role.role);
                  return (
                    <tr key={role.role}>
                      <th scope="row" className="co-table__role">
                        {role.role}
                      </th>
                      <td className="is-num co-table__ctc">{ctc ? `₹${ctc}` : '—'}</td>
                      <td className="is-num co-table__placed">
                        <span className="co-table__count">{role.students}</span>
                        <span
                          className="co-table__share"
                          role="img"
                          aria-label={`${shareOf(role.students, placed)}% of placements`}
                        >
                          <span style={{ width: `${shareOf(role.students, placed)}%` }} />
                        </span>
                      </td>
                      <td className="is-date co-table__date">
                        {studentsLoading ? (
                          <Skeleton width="sm" height="sm" />
                        ) : at ? (
                          formatDate(at)
                        ) : (
                          '—'
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </section>
  );
}
