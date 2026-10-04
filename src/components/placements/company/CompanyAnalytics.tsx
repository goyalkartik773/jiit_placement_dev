import { StateShell } from '../../common/StateShell/StateShell';
import { Card } from '../../ui/Card/Card';
import type { DonutSegment } from '../../ui/DonutChart/DonutChart';
import type { CompanyRow } from '../../../types/dashboard.types';
import { BranchDistribution } from './BranchDistribution';
import { CampusDistribution } from './CampusDistribution';
import { RolePlacementChart } from './RolePlacementChart';
import { SectionHead } from './SectionHead';
import { rankedBreakdowns, rankedRoles } from './companyView';
import './CompanyAnalytics.scss';

/**
 * PLACEMENT ANALYTICS — role performance | branch | campus.
 *
 * Three views of the SAME figure (students placed at this company), so all
 * three are drawn in one blue and none of them carries a legend the others
 * do not. Each panel states its own empty condition in words rather than
 * drawing an empty axis.
 */
export function CompanyAnalytics({ row }: { row: CompanyRow }) {
  const roles = rankedRoles(row);
  const branches = rankedBreakdowns(row, 'branch');
  const campuses = rankedBreakdowns(row, 'campus');
  const placed = row.placedstudents;

  const segments: DonutSegment[] = campuses.map((entry) => ({ label: entry.label, value: entry.students }));
  const roleTotal = roles.reduce((sum, role) => sum + (role.students ?? 0), 0);

  return (
    <section className="co-section" aria-labelledby="co-analytics-title">
      <SectionHead
        eyebrow="Placement analytics"
        title="Performance across roles, branches and campuses"
        id="co-analytics-title"
        sub={
          placed > 0
            ? `${placed.toLocaleString('en-IN')} students placed, split three ways. Every chart counts the same placements.`
            : 'Nothing has been recorded for this company yet.'
        }
      />

      <div className="co-analytics">
        <Card as="section" className="co-panel co-panel--roles" ariaLabel="Placement performance by role">
          <h3 className="co-panel__title">Placement performance by role</h3>
          {roles.length === 0 || roleTotal <= 0 ? (
            <StateShell
              className="co-empty"
              icon="chart"
              title="No placement data available yet"
              description={
                roles.length === 0
                  ? 'This company has no mapped roles to chart.'
                  : 'No student has been matched to any of this company’s roles.'
              }
            />
          ) : (
            <RolePlacementChart rows={roles.map((role) => ({ label: role.role, value: role.students }))} />
          )}
        </Card>

        <Card as="section" className="co-panel" ariaLabel="Placement by branch">
          <h3 className="co-panel__title">Placement by branch</h3>
          {branches.length === 0 ? (
            <StateShell
              className="co-empty"
              icon="layers"
              title="No branch data"
              description="Branch distribution will appear once placement records are available."
            />
          ) : (
            <BranchDistribution rows={branches.map((entry) => ({ label: entry.label, value: entry.students }))} />
          )}
        </Card>

        <Card as="section" className="co-panel" ariaLabel="Campus distribution">
          <h3 className="co-panel__title">Campus distribution</h3>
          {segments.length === 0 ? (
            <StateShell
              className="co-empty"
              icon="pin"
              title="No campus data"
              description="Campus split will appear once placement records are available."
            />
          ) : (
            <CampusDistribution segments={segments} total={placed} />
          )}
        </Card>
      </div>
    </section>
  );
}
