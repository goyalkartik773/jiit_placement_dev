import { useEffect, useMemo, useState } from 'react';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
import { Icon } from '../../components/common/Icon/Icon';
import { EligibilityFilters, validateCgpa, type EligibilityDraft } from '../../components/eligibility/EligibilityFilters/EligibilityFilters';
import { EligibilitySummary } from '../../components/eligibility/EligibilitySummary/EligibilitySummary';
import { EligibilityTable } from '../../components/eligibility/EligibilityTable/EligibilityTable';
import { useEligibility } from '../../hooks/useEligibility';
import { formatDateTime } from '../../utils/format';
import {
  applyEligibilityFilters,
  DEFAULT_ELIGIBILITY_FILTERS,
  filterByTab,
  hasActiveEligibilityFilters,
  sortForDisplay,
  summarizeEligibility,
  type EligibilityFilters as Filters,
  type EligibilityTab,
} from '../../utils/eligibility';
import './Eligibility.scss';

const DEFAULT_PAGE_SIZE = 20;

const INITIAL_DRAFT: EligibilityDraft = { cgpaText: '', course: null, program: null };

export function Eligibility() {
  // ----- Draft inputs: edited freely, sent to the server only on Apply -----
  const [draft, setDraft] = useState<EligibilityDraft>(INITIAL_DRAFT);
  const [applied, setApplied] = useState<EligibilityDraft>(INITIAL_DRAFT);
  const [cgpaError, setCgpaError] = useState<string | null>(null);

  // ----- Display filters: applied in memory over the loaded verdicts -----
  const [filters, setFilters] = useState<Filters>(DEFAULT_ELIGIBILITY_FILTERS);
  const [tab, setTab] = useState<EligibilityTab>('all');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);

  const { data, initialLoading, refreshing, error, reload } = useEligibility(applied);

  // ----- Apply: validate, then push the profile to the evaluator -----
  const applyDraft = () => {
    const validation = validateCgpa(draft.cgpaText);
    if (validation) {
      setCgpaError(validation);
      return;
    }
    setCgpaError(null);
    // Blank means "not provided" (the service omits the param entirely) — it
    // is never coerced to 0.
    const cgpa = draft.cgpaText.trim() === '' ? null : Number(draft.cgpaText.trim());
    setApplied({ ...draft, cgpa });
    setPage(1);
  };

  const resetAll = () => {
    setDraft(INITIAL_DRAFT);
    setApplied(INITIAL_DRAFT);
    setFilters(DEFAULT_ELIGIBILITY_FILTERS);
    setCgpaError(null);
    setTab('all');
    setPage(1);
    setPageSize(DEFAULT_PAGE_SIZE);
  };

  const jobs = data?.jobs ?? [];

  // Presentation filters → the rows every count below is derived from.
  const matched = useMemo(() => applyEligibilityFilters(jobs, filters), [jobs, filters]);
  const summary = useMemo(() => summarizeEligibility(matched), [matched]);

  const tabCounts = useMemo(
    () => ({
      all: matched.length,
      Eligible: matched.filter((job) => job.verdict === 'Eligible').length,
      Ineligible: matched.filter((job) => job.verdict === 'Ineligible').length,
      Unresolved: matched.filter((job) => job.verdict === 'Unresolved').length,
    }),
    [matched],
  );

  const visible = useMemo(() => sortForDisplay(filterByTab(matched, tab)), [matched, tab]);

  // A new filter/tab can leave the page index past the end — clamp it back.
  useEffect(() => {
    const totalPages = Math.max(1, Math.ceil(visible.length / pageSize));
    if (page > totalPages) setPage(totalPages);
  }, [visible.length, pageSize, page]);

  // Changing display filters returns to page 1 so the reader never lands on
  // an empty tail page after narrowing the set.
  const updateFilters = (patch: Partial<Filters>) => {
    setFilters((current) => ({ ...current, ...patch }));
    setPage(1);
  };

  const awaitingProfile = (applied.cgpa === null || applied.cgpa === undefined) && !applied.course;

  const profileLine = useMemo(() => {
    const parts: string[] = [];
    const cgpa = data?.cgpa ?? applied.cgpa;
    if (cgpa !== null && cgpa !== undefined) parts.push(`CGPA ${cgpa}`);
    if (applied.course) parts.push(applied.course);
    if (applied.program) parts.push(applied.program);
    return parts.length > 0 ? parts.join(' · ') : 'No profile applied';
  }, [data?.cgpa, applied.cgpa, applied.course, applied.program]);

  const countLabel = data
    ? `${visible.length} of ${matched.length} job record${matched.length === 1 ? '' : 's'} shown`
    : 'Evaluating jobs…';

  return (
    <div className="page eligibility-page">
      {/* ----- Page head ----- */}
      <section className="page-head">
        <div className="page-head__text">
          <p className="page-head__eyebrow">Placement season · Server-evaluated</p>
          <h1 className="page-head__title">CGPA Eligibility Dashboard</h1>
          <p className="page-head__count" aria-live="polite">
            {profileLine} — {countLabel}
            {refreshing ? <span className="eligibility-page__refreshing"> Updating…</span> : null}
          </p>
        </div>
      </section>

      {/* ----- Filters ----- */}
      <div className="eligibility-panel">
        <EligibilityFilters
          draft={draft}
          onDraftChange={(patch) => {
            setDraft((current) => ({ ...current, ...patch }));
            if (cgpaError && patch.cgpaText !== undefined) setCgpaError(null);
          }}
          filters={filters}
          onFiltersChange={updateFilters}
          onApply={applyDraft}
          onReset={resetAll}
          cgpaError={cgpaError}
          filtersActive={hasActiveEligibilityFilters(filters)}
          applying={refreshing}
        />
      </div>

      {/* ----- Branch caveat: CGPA alone cannot settle branch eligibility ----- */}
      {!applied.course ? (
        <p className="eligibility-page__notice">
          <Icon name="info" size={15} />
          <span>
            No branch selected — jobs that restrict by degree discipline stay <strong>Unresolved</strong> rather than
            being assumed eligible. Select your branch and press Apply for a definitive verdict on those.
          </span>
        </p>
      ) : null}

      {error ? (
        <ErrorState
          title="Could not load eligibility data"
          message={error.message}
          onRetry={reload}
        />
      ) : (
        <>
          <EligibilitySummary summary={summary} busy={refreshing} />

          <EligibilityTable
            rows={visible}
            tabCounts={tabCounts}
            activeTab={tab}
            onTabChange={(next) => {
              setTab(next);
              setPage(1);
            }}
            page={page}
            pageSize={pageSize}
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size);
              setPage(1);
            }}
            initialLoading={initialLoading}
            awaitingProfile={awaitingProfile}
          />

          {data ? (
            <p className="eligibility-page__footnote">
              Verdicts computed server-side from the recorded eligibility criteria ·{' '}
              {data.dataAsOf ? `criteria as of ${formatDateTime(data.dataAsOf)}` : 'criteria freshness unavailable'} ·{' '}
              generated {formatDateTime(data.generatedAt)}
            </p>
          ) : null}
        </>
      )}
    </div>
  );
}
