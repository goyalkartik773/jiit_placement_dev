import { useCallback, useMemo, useRef, useState, type MouseEvent as ReactMouseEvent } from 'react';
import { useParams } from 'react-router-dom';
import { ButtonLink } from '../../components/common/Button/Button';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
import { NotFoundState } from '../../components/common/NotFoundState/NotFoundState';
import { CompanyAnalytics } from '../../components/placements/company/CompanyAnalytics';
import { CompanyHero } from '../../components/placements/company/CompanyHero';
import { CompanyJobsDialog } from '../../components/placements/company/CompanyJobsDialog';
import { CompanyKpis } from '../../components/placements/company/CompanyKpis';
import { PlacementTimeline } from '../../components/placements/company/PlacementTimeline';
import { RecentPlacementActivity } from '../../components/placements/company/RecentPlacementActivity';
import { RolesTable } from '../../components/placements/company/RolesTable';
import { PlacedStudentsDialog } from '../../components/placements/PlacedStudents/PlacedStudentsDialog';
import { useCompanyPlacement } from '../../hooks/useCompanyPlacement';
import { useCompanyRoster } from '../../hooks/useCompanyRoster';
import { ArchivedNote } from '../../season/SeasonLabels';
import { LIVE_SEASON, useSeason } from '../../season/SeasonProvider';
import { ctcByRole } from '../../components/placements/company/companyView';
import { CompanyPlacementSkeleton } from './CompanyPlacementSkeleton';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './CompanyPlacement.scss';

/**
 * Company placement intelligence — the container.
 *
 * Information architecture, top to bottom:
 *   breadcrumb + hero · KPI row · analytics (role | branch | campus)
 *   roles table | placement timeline · recent activity · student drill-down
 *
 * It owns almost nothing itself: two data hooks on the left, two dialog
 * openers on the right, and the composition of presentational sections in
 * between. Every figure it prints is resolved inside `companyView.ts` from
 * one of the two existing reads — nothing is fetched twice, and nothing is
 * invented when a field is missing (an absent value renders an em dash).
 *
 * DATA, exactly two feeds, both already in production:
 *   GET /api/placements/company-wise?search={name}   -> the row (header, KPIs,
 *                                                       analytics, roles)
 *   GET /api/placements/jobs/{id}/placed-students    -> the roster, once per
 *                                                       job of this company
 *                                                       (timeline, activity,
 *                                                       Explore Students)
 * No backend change was needed for any section of this page.
 */

/**
 * The route segment may arrive percent-encoded depending on how the browser
 * matched it. Decoding twice is harmless for a plain name and a malformed
 * sequence is kept as-is rather than throwing a `URIError` at render time.
 */
function routeKey(value: string | undefined): string {
  if (!value) return '';
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

export function CompanyPlacement() {
  const { company } = useParams<{ company: string }>();
  const key = routeKey(company);

  // Tab identity is the company itself: "Amazon · JIIT Placement".
  useDocumentTitle(company || 'Placements');

  const { row, loading, notFound, error, reload } = useCompanyPlacement(key);
  const { isHistorical, setSeason } = useSeason();
  const jobIds = useMemo(() => (row?.jobs ?? []).map((job) => job.id), [row]);
  // The roster is keyed by jobId live, but by COMPANY on the archive (the
  // snapshot has no live job postings) — the hook picks the right route.
  const roster = useCompanyRoster(jobIds, row?.company);

  // Role -> the CTC this screen prints for that seat. Offer data first, the
  // company's own posting second (see `ctcByRole`): most congratulation mails
  // name a role and no figure, so without it the roles table, the activity
  // preview and the roster dialog all read "Not disclosed" for seats the
  // posting prices outright (Infosys L1 / L2 / L3).
  const ctcs = useMemo(() => (row ? ctcByRole(row) : null), [row]);

  const [studentsOpen, setStudentsOpen] = useState(false);
  const [jobsOpen, setJobsOpen] = useState(false);
  const studentsTrigger = useRef<HTMLElement | null>(null);
  const jobsTrigger = useRef<HTMLElement | null>(null);

  // The trigger is captured from the click so focus can return to it when the
  // dialog closes — `event.currentTarget` is read synchronously, before React
  // finishes dispatching, so the element reference stays valid.
  const openStudents = useCallback((event: ReactMouseEvent<HTMLButtonElement>) => {
    studentsTrigger.current = event.currentTarget;
    setStudentsOpen(true);
  }, []);

  const openJobs = useCallback((event: ReactMouseEvent<HTMLButtonElement>) => {
    jobsTrigger.current = event.currentTarget;
    setJobsOpen(true);
  }, []);

  // "View all activity" is the second door into the same drill-down, so it
  // reuses whatever control is currently focused as its focus-return target.
  const openStudentsFromActivity = useCallback(() => {
    studentsTrigger.current = (document.activeElement as HTMLElement) ?? null;
    setStudentsOpen(true);
  }, []);

  // ----- Loading: a skeleton of THIS layout, never a blank page -----------
  if (loading) {
    return (
      <div className="page page--company" aria-busy="true">
        <CompanyPlacementSkeleton />
      </div>
    );
  }

  // ----- Hard failure of the single row read ------------------------------
  if (error && !row) {
    return (
      <div className="page page--company">
        <ErrorState title="Could not load this company" message={error.message} onRetry={reload} />
      </div>
    );
  }

  // ----- The feed answered but nothing matched the key --------------------
  if (notFound || !row) {
    return (
      <div className="page page--company">
        <NotFoundState
          title="Company not found"
          description={`No company named “${key}” has any job on record.`}
          action={<ButtonLink to="/placements">Back to placements</ButtonLink>}
        />
      </div>
    );
  }

  return (
    <div className="page page--company">
      {/* The archive says so in words before a single figure is read. */}
      {isHistorical ? <ArchivedNote onSwitchToLive={() => setSeason(LIVE_SEASON)} /> : null}

      <CompanyHero row={row} onExploreStudents={openStudents} onViewJobs={openJobs} />

      <CompanyKpis row={row} />

      <CompanyAnalytics row={row} />

      <div className="co-split">
        <RolesTable row={row} students={roster.students} studentsLoading={roster.loading} />
        <PlacementTimeline
          students={roster.students}
          loading={roster.loading}
          error={roster.error}
          partial={roster.partial}
        />
      </div>

      <RecentPlacementActivity
        students={roster.students}
        loading={roster.loading}
        error={roster.error}
        partial={roster.partial}
        ctcByRole={ctcs}
        onViewAll={openStudentsFromActivity}
      />

      {/* The drill-down: one dialog, one set of filters, fed by the same
          roster the timeline and activity table already read. */}
      {studentsOpen ? (
        <PlacedStudentsDialog
          source={{
            kind: 'company',
            company: row.company,
            students: roster.students,
            loading: roster.loading,
            error: roster.error,
            onRetry: roster.reload,
          }}
          ctcByRole={ctcs}
          trigger={studentsTrigger.current}
          onClose={() => setStudentsOpen(false)}
        />
      ) : null}

      {jobsOpen ? (
        <CompanyJobsDialog
          company={row.company}
          jobs={row.jobs ?? []}
          trigger={jobsTrigger.current}
          onClose={() => setJobsOpen(false)}
        />
      ) : null}
    </div>
  );
}
