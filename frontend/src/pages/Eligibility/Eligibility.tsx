import { useEffect, useMemo, useState } from 'react';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
import { Icon } from '../../components/common/Icon/Icon';
import {
  EligibilityFilters,
  isProfileComplete,
  toEligibilityParams,
  type EligibilityDraft,
} from '../../components/eligibility/EligibilityFilters/EligibilityFilters';
import { EligibilitySummary } from '../../components/eligibility/EligibilitySummary/EligibilitySummary';
import { EligibilityTable } from '../../components/eligibility/EligibilityTable/EligibilityTable';
import { useEligibility } from '../../hooks/useEligibility';
import type { EligibilityParams } from '../../services/eligibilityService';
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

const INITIAL_DRAFT: EligibilityDraft = {
  program: '',
  course: '',
  cgpaText: '',
  classXText: '',
  classXIIText: '',
  gapYear: '',
};

export function Eligibility() {
  // ----- Draft inputs: edited freely, sent to the server only on Apply -----
  const [draft, setDraft] = useState<EligibilityDraft>(INITIAL_DRAFT);
  // The evaluated profile; null until the first complete profile is applied —
  // the dashboard NEVER fetches with an incomplete profile (the API requires
  // all six fields and answers 400 otherwise).
  const [applied, setApplied] = useState<EligibilityParams | null>(null);

  // ----- Display filters: applied in memory over the loaded verdicts -----
  const [filters, setFilters] = useState<Filters>(DEFAULT_ELIGIBILITY_FILTERS);
  const [tab, setTab] = useState<EligibilityTab>('all');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);

  const { data, initialLoading, refreshing, error, reload } = useEligibility(applied);

  // ----- Apply: validate, then push the complete profile to the evaluator -----
  const applyDraft = () => {
    if (!isProfileComplete(draft)) return; // Apply is disabled anyway — belt & braces
    setApplied(toEligibilityParams(draft));
    setPage(1);
  };

  const resetAll = () => {
    setDraft(INITIAL_DRAFT);
    setApplied(null);
    setFilters(DEFAULT_ELIGIBILITY_FILTERS);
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

  const awaitingProfile = applied === null;

  const profileLine = useMemo(() => {
    if (!applied) return 'No profile applied';
    return [
      `CGPA ${applied.cgpa}`,
      applied.course,
      applied.program,
      `Class X ${applied.classx}%`,
      `Class XII ${applied.classxii}%`,
      applied.gapyear ? 'Gap year: Yes' : 'Gap year: No',
    ].join(' · ');
  }, [applied]);

  const countLabel = data
    ? `${visible.length} of ${matched.length} job record${matched.length === 1 ? '' : 's'} shown`
    : applied
      ? 'Evaluating jobs…'
      : 'complete your profile, then press Apply';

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

      {/* ----- Profile + display filters ----- */}
      <div className="eligibility-panel">
        <EligibilityFilters
          draft={draft}
          onDraftChange={(patch) => setDraft((current) => ({ ...current, ...patch }))}
          filters={filters}
          onFiltersChange={updateFilters}
          onApply={applyDraft}
          onReset={resetAll}
          filtersActive={hasActiveEligibilityFilters(filters)}
          applying={refreshing}
        />
      </div>

      {/* ----- Honest note: the gap-year input never invents a rule ----- */}
      <p className="eligibility-page__notice">
        <Icon name="info" size={15} />
        <span>
          <strong>Gap year is part of your profile only.</strong> The recorded eligibility criteria contain no
          structured gap-year rules, so your answer never changes a verdict — it is not silently converted into one
          either. Every other field (CGPA, branch, program, Class X %, Class XII %) is evaluated against the recorded
          criteria.
        </span>
      </p>

      {error ? (
        <ErrorState title="Could not load eligibility data" message={error.message} onRetry={reload} />
      ) : (
        <>
          {data ? <EligibilitySummary summary={summary} busy={refreshing} /> : null}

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

          <p className="eligibility-page__footnote">
            Verdicts computed server-side from the recorded criteria — a recorded cutoff higher than your value is{' '}
            <strong>Not eligible</strong>, everything else is <strong>Eligible</strong>. UG requirements compare to
            your CGPA (percentage-scale criteria are read on the site's 10-point scale, CGPA × 10 = %); Class X / XII
            requirements compare to your school percentages; ITI-track lines belong to another qualification and are
            never compared.
            {data ? (
              <>
                {' '}
                · criteria as of{' '}
                {data.dataAsOf ? formatDateTime(data.dataAsOf) : 'freshness unavailable'} · generated{' '}
                {formatDateTime(data.generatedAt)}
              </>
            ) : null}
          </p>
        </>
      )}
    </div>
  );
}
