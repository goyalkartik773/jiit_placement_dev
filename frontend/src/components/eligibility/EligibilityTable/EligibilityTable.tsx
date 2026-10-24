import { Link } from 'react-router-dom';
import { Badge } from '../../common/Badge/Badge';
import { CtcChip } from '../../common/CtcChip/CtcChip';
import { Icon } from '../../common/Icon/Icon';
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
  /** True while the first load is in flight — skeletons instead of an empty state. */
  initialLoading: boolean;
  /** No complete profile has been applied yet — verdicts cannot exist at all. */
  awaitingProfile: boolean;
}

/**
 * One-line verdict explanation. Eligible = all recorded criteria met;
 * Ineligible = ALL failing requirements joined, never just the first one, so
 * the student sees every reason at once.
 */
function reasonText(job: EligibleJob): string {
  if (job.verdict === 'Eligible') return 'All recorded criteria met.';
  if (job.reasons.length > 0) return job.reasons.map((reason) => reason.detail).join(' · ');
  return 'No reason recorded.';
}

/** The job's recorded marks requirements that apply to this profile. */
function requirementsText(job: EligibleJob): string {
  return job.requirements.length > 0 ? job.requirements.join(' · ') : 'None recorded for your profile';
}

/**
 * The dashed empty-state panel: a checklist card under a magnifier, then the
 * line that says what is missing. Drawn inline (token-fed fills, ~10 nodes)
 * so it ships no image request and re-skins with the season like everything
 * else. Decorative — the copy carries the whole message.
 */
function EligibilityEmpty({ variant }: { variant: 'awaiting' | 'no-match' }) {
  const awaiting = variant === 'awaiting';
  return (
    <div className="eligibility-empty" role="status">
      <svg className="eligibility-empty__art" viewBox="0 0 118 104" aria-hidden="true" focusable="false">
        <rect className="em-card" x="6" y="8" width="74" height="72" rx="9" />
        <circle className="em-dot" cx="24" cy="30" r="5" />
        <rect className="em-line" x="36" y="26" width="32" height="7" rx="3.5" />
        <circle className="em-dot" cx="24" cy="50" r="5" />
        <rect className="em-line" x="36" y="46" width="32" height="7" rx="3.5" />
        <circle className="em-dot" cx="24" cy="70" r="5" />
        <rect className="em-line" x="36" y="66" width="20" height="7" rx="3.5" />
        <circle className="em-glass" cx="78" cy="58" r="22" />
        <path className="em-handle" d="m94 74 14 14" />
        {awaiting ? <path className="em-check" d="m70 58 6 6 11-12" /> : null}
      </svg>
      <div className="eligibility-empty__text">
        <p className="eligibility-empty__title">
          {awaiting ? 'Fill your profile to see eligibility results' : 'No jobs match these filters'}
        </p>
        <p className="eligibility-empty__desc">
          {awaiting
            ? 'Program, branch, CGPA, Class X %, Class XII % and the gap-year answer are all required — a job is only scored against a complete profile, never guessed. Fill the six fields above and press Check eligibility.'
            : 'Try a different tab, widen the package range, or reset the display filters in the advanced panel above.'}
        </p>
      </div>
    </div>
  );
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

  // Before a profile exists there are NO verdicts at all — tabs whose counts
  // are all zero help nobody, so the dashed "fill your profile" panel stands
  // alone on the page (it is its own surface, no results card around it).
  if (awaitingProfile) {
    return <EligibilityEmpty variant="awaiting" />;
  }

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
          <EligibilityEmpty variant="no-match" />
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
                    <th scope="col">Cutoff</th>
                    <th scope="col">Requirements</th>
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
                        <CtcChip
                          package={job.package}
                          packageinfo={job.packageInfo}
                          company={job.company}
                          jobProfile={job.jobProfile}
                          size="sm"
                        />
                      </td>
                      <td className="is-num eligibility-table__cutoff">
                        {job.cutoffDisplay ?? <span title="No cutoff recorded">—</span>}
                      </td>
                      <td className="eligibility-table__reqs" title={requirementsText(job)}>
                        {requirementsText(job)}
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
