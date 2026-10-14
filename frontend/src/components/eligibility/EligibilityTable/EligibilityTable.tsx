import { Link } from 'react-router-dom';
import { Badge } from '../../common/Badge/Badge';
import { CtcChip } from '../../common/CtcChip/CtcChip';
import { Icon } from '../../common/Icon/Icon';
import { StateShell } from '../../common/StateShell/StateShell';
import { Pagination } from '../../jobs/Pagination/Pagination';
import type { EligibleJob, EligibilityVerdict } from '../../../types/eligibility.types';
import {
  ELIGIBILITY_TABS,
  verdictLabel,
  verdictTone,
  type EligibilityTab,
} from '../../../utils/eligibility';
import './EligibilityTable.scss';

interface EligibilityTableProps {
  /** Rows after presentation filters AND the active tab. */
  rows: EligibleJob[];
  /** Counts per tab, from the filter-matched set (before the tab is applied). */
  tabCounts: Record<EligibilityTab, number>;
  activeTab: EligibilityTab;
  onTabChange: (tab: EligibilityTab) => void;
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
  /** True on the very first load — renders skeletons instead of an empty state. */
  initialLoading: boolean;
  /** The applied profile has no CGPA — the reason most verdicts are Unresolved. */
  awaitingProfile: boolean;
}

/** One-line verdict explanation: the first reason, or the "all met" case. */
function reasonText(job: EligibleJob): string {
  if (job.verdict === 'Eligible') {
    return job.reasons[0]?.detail ?? 'All recorded criteria met.';
  }
  return job.reasons[0]?.detail ?? 'See details for the recorded criteria.';
}

export function EligibilityTable({
  rows,
  tabCounts,
  activeTab,
  onTabChange,
  page,
  pageSize,
  onPageChange,
  onPageSizeChange,
  initialLoading,
  awaitingProfile,
}: EligibilityTableProps) {
  const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pageRows = rows.slice((safePage - 1) * pageSize, safePage * pageSize);

  return (
    <section className="eligibility-results" aria-label="Eligibility results">
      {/* ----- Verdict tabs, each with its own reconciling count ----- */}
      <div className="eligibility-tabs" role="tablist" aria-label="Filter by verdict">
        {ELIGIBILITY_TABS.map((tab) => {
          const count = tabCounts[tab.key];
          const selected = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              id={`elig-tab-${tab.key}`}
              aria-selected={selected}
              aria-controls="elig-tabpanel"
              className={`eligibility-tabs__tab${selected ? ' is-active' : ''}`}
              onClick={() => onTabChange(tab.key)}
            >
              <span>{tab.label}</span>
              <span className="eligibility-tabs__count">{count}</span>
            </button>
          );
        })}
      </div>

      <div
        id="elig-tabpanel"
        role="tabpanel"
        aria-labelledby={`elig-tab-${activeTab}`}
        className="eligibility-results__panel"
      >
        {initialLoading ? (
          <div className="eligibility-table eligibility-table--skeleton" role="status" aria-label="Loading results">
            {Array.from({ length: 6 }, (_, index) => (
              <div className="eligibility-row eligibility-row--skeleton" key={index} aria-hidden="true">
                <span className="eligibility-row__skel eligibility-row__skel--lg" />
                <span className="eligibility-row__skel" />
                <span className="eligibility-row__skel eligibility-row__skel--sm" />
              </div>
            ))}
          </div>
        ) : rows.length === 0 ? (
          awaitingProfile ? (
            <StateShell
              icon="checklist"
              title="Enter your CGPA to see verdicts"
              description="Until a CGPA is applied, eligibility cannot be decided — every job stays Unresolved rather than being guessed. Add your CGPA (and a branch for discipline-specific checks), then press Apply."
            />
          ) : (
            <StateShell
              icon="search"
              title="No jobs match these filters"
              description="Try a different tab, widen the package range, or reset the display filters."
            />
          )
        ) : (
          <>
            <div className="eligibility-tablewrap">
              <table className="eligibility-table">
                <caption className="sr-only">
                  Jobs with their eligibility verdict for the applied student profile
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Company</th>
                    <th scope="col">Job</th>
                    <th scope="col" className="is-num">
                      Package
                    </th>
                    <th scope="col" className="is-num">
                      Cutoff
                    </th>
                    <th scope="col">Status</th>
                    <th scope="col">Verdict</th>
                    <th scope="col">Reason</th>
                    <th scope="col">
                      <span className="sr-only">Details</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((job) => (
                    <tr key={job.id}>
                      <th scope="row" className="eligibility-table__company">
                        {job.company}
                      </th>
                      <td className="eligibility-table__job">
                        <span className="eligibility-table__profile">{job.jobProfile}</span>
                        <span className="eligibility-table__meta">
                          {job.jobType}
                          {job.location ? ` · ${job.location}` : ''}
                        </span>
                      </td>
                      <td className="is-num">
                        <CtcChip package={job.package} packageinfo={job.packageInfo} size="sm" />
                      </td>
                      <td className="is-num eligibility-table__cutoff">
                        {job.cutoffDisplay ?? <span title="No cutoff recorded">—</span>}
                      </td>
                      <td>
                        <Badge tone={job.isOpen ? 'success' : 'neutral'}>{job.isOpen ? 'Open' : 'Closed'}</Badge>
                        <span className="eligibility-table__deadline">{job.openDetail}</span>
                      </td>
                      <td>
                        <Badge tone={verdictTone(job.verdict as EligibilityVerdict)}>
                          {verdictLabel(job.verdict)}
                        </Badge>
                      </td>
                      <td className="eligibility-table__reason" title={reasonText(job)}>
                        {reasonText(job)}
                      </td>
                      <td className="eligibility-table__action">
                        <Link
                          className="eligibility-table__link"
                          to={`/jobs/${job.id}`}
                          aria-label={`View details for ${job.company} — ${job.jobProfile}`}
                        >
                          <Icon name="external-link" size={15} />
                          <span>Details</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <Pagination
              page={safePage}
              totalPages={totalPages}
              pageSize={pageSize}
              totalCount={rows.length}
              itemCount={pageRows.length}
              noun="job"
              onPageChange={onPageChange}
              onPageSizeChange={onPageSizeChange}
            />
          </>
        )}
      </div>
    </section>
  );
}
