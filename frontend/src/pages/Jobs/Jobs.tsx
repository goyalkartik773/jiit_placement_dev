import { useEffect, useMemo, useState } from 'react';
import { useDebounce } from '../../hooks/useDebounce';
import { useJobs } from '../../hooks/useJobs';
import { Button } from '../../components/common/Button/Button';
import { EmptyState } from '../../components/common/EmptyState/EmptyState';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
import { Icon } from '../../components/common/Icon/Icon';
import { JobList } from '../../components/jobs/JobList/JobList';
import { JobListSkeleton } from '../../components/jobs/JobList/JobListSkeleton';
import { JobsToolbar } from '../../components/jobs/JobsToolbar/JobsToolbar';
import { Pagination } from '../../components/jobs/Pagination/Pagination';
import { TierLegend } from '../../components/jobs/TierLegend/TierLegend';
import { DEFAULT_FILTERS, applyFilters, extractFilterOptions, hasActiveFilters, type JobFilters } from '../../utils/jobList';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { LIVE_SEASON, useSeason, useSessionEyebrow } from '../../season/SeasonProvider';
import { ArchivedNote } from '../../season/SeasonLabels';
import { HiredWithoutPosting } from '../../season/HiredWithoutPosting';
import './Jobs.scss';

const DEFAULT_PAGE_SIZE = 20;

/**
 * Jobs listing page (container).
 *
 * Owns query state only; fetching lives in useJobs → jobService → apiClient.
 *
 * The hook hands over the COMPLETE catalogue, so filtering and sorting run
 * client-side over every job and pagination slices the result. That is what
 * makes the toolbar's four selects live on first load: they used to be
 * disabled until `items.length === totalCount`, and the API caps a page at
 * 100 while the table held 105, so that gate never opened.
 */
export function Jobs() {
  useDocumentTitle('Jobs');
  const { isHistorical, setSeason } = useSeason();
  const sessionEyebrow = useSessionEyebrow();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);
  const [searchInput, setSearchInput] = useState('');
  const [filters, setFilters] = useState<JobFilters>(DEFAULT_FILTERS);

  const debouncedSearch = useDebounce(searchInput, 400);
  const search = debouncedSearch.trim();

  const { data, initialLoading, refreshing, error, reload } = useJobs(search);

  const items = useMemo(() => data?.items ?? [], [data]);
  // Refinement only claims to be complete when every page actually arrived.
  const refineAvailable = Boolean(data && !error && data.complete);

  const options = useMemo(() => extractFilterOptions(items), [items]);
  const filtersActive = hasActiveFilters(filters);

  const visibleJobs = useMemo(
    () => (refineAvailable ? applyFilters(items, filters) : items),
    [refineAvailable, items, filters],
  );

  // A new search or a new filter always restarts at page 1 — and a filter
  // change can empty the current page, which must not leave the reader on
  // "Page 4 of 0".
  const totalPages = Math.max(1, Math.ceil(visibleJobs.length / pageSize));
  useEffect(() => {
    setPage(1);
  }, [search, filters, pageSize]);
  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);

  const pageItems = useMemo(
    () => visibleJobs.slice((page - 1) * pageSize, page * pageSize),
    [visibleJobs, page, pageSize],
  );

  const updateFilters = (patch: Partial<JobFilters>) => setFilters((current) => ({ ...current, ...patch }));
  const clearSearch = () => setSearchInput('');

  const heading = search
    ? `Results for “${search}”`
    : isHistorical
      ? 'Archived job postings'
      : 'Posted opportunities';
  const countLabel = data
    ? refineAvailable && filtersActive
      ? `${visibleJobs.length} of ${data.totalCount} job${data.totalCount === 1 ? '' : 's'}`
      : `${data.totalCount} job${data.totalCount === 1 ? '' : 's'}`
    : 'Loading jobs…';

  return (
    <div className="page jobs-page">
      {/* ----- Page head ----- */}
      <section className="page-head">
        <div className="page-head__text">
          <p className="page-head__eyebrow">{sessionEyebrow}</p>
          <h1 className="page-head__title">{heading}</h1>
          <p className="page-head__count" aria-live="polite">
            {countLabel}
            {refreshing ? <span className="page-head__refreshing"> Updating…</span> : null}
          </p>
        </div>
      </section>

      {/* In the archive these are the SNAPSHOT's frozen postings — say so up top. */}
      {isHistorical ? <ArchivedNote onSwitchToLive={() => setSeason(LIVE_SEASON)} /> : null}

      {/* ----- One white filter panel: search + groups + legend + hint ----- */}
      <div className="jobs-filter-panel">
        <JobsToolbar
          searchInput={searchInput}
          onSearchChange={setSearchInput}
          filters={filters}
          onFiltersChange={updateFilters}
          onClearFilters={() => setFilters(DEFAULT_FILTERS)}
          filtersActive={filtersActive}
          refineAvailable={refineAvailable}
          options={options}
        />

        {/* Fixed color-coding key — teaches tiers/criteria before the grid */}
        <TierLegend />

        {data && !refineAvailable ? (
          <p
            className="jobs-filter-hint"
            title="Refinement runs on the complete result set. The catalogue is larger than this page can load in one pass — search to narrow it first."
          >
            <Icon name="info" size={14} />
            Refine unlocks when all results are loaded
          </p>
        ) : null}
      </div>

      {/* ----- Result states ----- */}
      {error && !data ? (
        <ErrorState title="Could not load jobs" message={error.message} onRetry={reload} />
      ) : initialLoading ? (
        <JobListSkeleton count={6} />
      ) : error ? (
        <>
          <div className="jobs-page__banner" role="alert">
            <span>Refresh failed — showing the previously loaded jobs. {error.message}</span>
            <Button variant="soft" size="sm" icon="refresh" onClick={reload}>
              Retry
            </Button>
          </div>
          <JobList jobs={pageItems} refreshing />
        </>
      ) : items.length === 0 ? (
        search ? (
          <EmptyState
            title="No matching jobs"
            description={`Nothing matched “${search}”. Try a different company or role.`}
            action={
              <Button variant="primary" icon="x" onClick={clearSearch}>
                Clear search
              </Button>
            }
          />
        ) : (
          <EmptyState
            title="No jobs posted yet"
            description={
              isHistorical
                ? 'The archived 2025-26 snapshot contains no job postings.'
                : 'Jobs will appear here as soon as they are published to the API.'
            }
          />
        )
      ) : visibleJobs.length === 0 ? (
        <EmptyState
          title="No jobs match these filters"
          description="Adjust or clear the refinement filters to see more results."
          action={
            <Button variant="primary" icon="refresh" onClick={() => setFilters(DEFAULT_FILTERS)}>
              Clear filters
            </Button>
          }
        />
      ) : (
        <JobList jobs={pageItems} refreshing={refreshing} />
      )}

      {data && visibleJobs.length > 0 && !error ? (
        <Pagination
          page={page}
          totalPages={totalPages}
          pageSize={pageSize}
          totalCount={visibleJobs.length}
          itemCount={pageItems.length}
          disabled={refreshing}
          onPageChange={setPage}
          onPageSizeChange={(size) => {
            setPageSize(size);
            setPage(1);
          }}
        />
      ) : null}

      {/* Archive-only appendix: companies that hired but have no captured posting.
          Renders null in the live season — outcomes are fenced off from the job grid. */}
      <HiredWithoutPosting />
    </div>
  );
}
