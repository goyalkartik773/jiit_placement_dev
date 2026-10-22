import { useParams } from 'react-router-dom';
import { ButtonLink } from '../../components/common/Button/Button';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
import { NotFoundState } from '../../components/common/NotFoundState/NotFoundState';
import { JobDescription } from '../../components/jobs/JobDescription/JobDescription';
import { JobDocuments } from '../../components/jobs/JobDocuments/JobDocuments';
import { JobHeader } from '../../components/jobs/JobHeader/JobHeader';
import { JobMetrics } from '../../components/jobs/JobMetrics/JobMetrics';
import { JobOverview } from '../../components/jobs/JobOverview/JobOverview';
import { JobRequirements } from '../../components/jobs/JobRequirements/JobRequirements';
import { JobSelectionProcess } from '../../components/jobs/JobSelectionProcess/JobSelectionProcess';
import { JobDetailsSkeleton } from './JobDetailsSkeleton';
import { useJobDetails } from '../../hooks/useJobDetails';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { LIVE_SEASON, useSeason } from '../../season/SeasonProvider';
import { ArchivedNote } from '../../season/SeasonLabels';
import './JobDetails.scss';

/**
 * Job details page (container).
 *
 * Spec layout: breadcrumb bar + hero, one editorial metric strip, then a
 * 70/30 split — main column (description / qualifications / process) beside a
 * sidebar (documents / overview) that stacks below the main column under
 * 1080px. Every value comes from GET /api/jobs/{id}.
 */
export function JobDetails() {
  useDocumentTitle('Job Details');
  const { jobId } = useParams<{ jobId: string }>();
  // The hook reads the season from context and resolves the id against that
  // season's catalogue — an id from the other season lands on notFound.
  const { job, loading, error, notFound, reload } = useJobDetails(jobId);
  const { isHistorical, setSeason } = useSeason();

  if (loading) {
    return (
      <div className="page page--detail">
        <JobDetailsSkeleton />
      </div>
    );
  }

  if (error && !job && !notFound) {
    return (
      <div className="page page--detail">
        <ErrorState title="Could not load this job" message={error.message} onRetry={reload} />
      </div>
    );
  }

  if (notFound || !job) {
    return (
      <div className="page page--detail">
        <NotFoundState
          description={
            notFound
              ? isHistorical
                ? 'This job is not part of the archived 2025-26 snapshot. It may belong to the live season.'
                : 'This job does not exist in the placement database.'
              : 'The job could not be loaded.'
          }
          action={
            <ButtonLink to="/jobs" variant="primary" icon="arrow-left">
              Browse all jobs
            </ButtonLink>
          }
        />
      </div>
    );
  }

  return (
    <div className="page page--detail">
      <JobHeader job={job} />
      {isHistorical ? <ArchivedNote onSwitchToLive={() => setSeason(LIVE_SEASON)} /> : null}
      <JobMetrics job={job} />

      <div className="detail-split">
        <div className="detail-split__main">
          <JobDescription job={job} />
          <JobRequirements job={job} />
          <JobSelectionProcess job={job} />
        </div>

        <aside className="detail-split__side" aria-label="Documents and job overview">
          <JobDocuments jobId={job.id} documents={job.documents} />
          <JobOverview job={job} />
        </aside>
      </div>
    </div>
  );
}
