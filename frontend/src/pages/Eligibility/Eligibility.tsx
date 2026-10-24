import { useEffect, useMemo, useState } from 'react';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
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
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { LIVE_SEASON, useSeason, useSessionEyebrow } from '../../season/SeasonProvider';
import { ArchivedNote } from '../../season/SeasonLabels';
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
  useDocumentTitle('CGPA Eligibility');
  const { isHistorical, setSeason } = useSeason();
  const sessionEyebrow = useSessionEyebrow();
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
      : 'complete your profile, then press Check eligibility';

  return (
    <div className="page eligibility-page">
      {/* ----- Hero: session banner + the illustration ----- */}
      <section className="eligibility-hero">
        <div className="eligibility-hero__text">
          <p className="eligibility-hero__eyebrow">{sessionEyebrow}</p>
          <h1 className="eligibility-hero__title">CGPA Eligibility Dashboard</h1>
          <p className="eligibility-hero__sub">
            Check which opportunities match your academic profile — verdicts are computed
            server-side from every recorded cutoff, requirement and eligibility rule.
          </p>
          <p className="eligibility-hero__status" aria-live="polite">
            {profileLine} — {countLabel}
            {refreshing ? <span className="eligibility-hero__refreshing"> Updating…</span> : null}
          </p>
        </div>

        {/* Decorative: a record card with the session's cap resting on it.
            Every fill/stroke is a season token, so the art flips blue ->
            bronze with the archive and stays legible on the dark theme. */}
        <svg
          className="eligibility-hero__art"
          viewBox="0 0 152 134"
          aria-hidden="true"
          focusable="false"
        >
          <rect className="art-doc" x="54" y="46" width="76" height="74" rx="9" />
          <rect className="art-line" x="66" y="78" width="52" height="6" rx="3" />
          <rect className="art-line" x="66" y="90" width="52" height="6" rx="3" />
          <rect className="art-line" x="66" y="102" width="34" height="6" rx="3" />
          <path
            className="art-cap-band"
            d="M44 42v18c0 7.7 13.9 14 31 14s31-6.3 31-14V42Z"
          />
          <path className="art-cap" d="M74 14 128 35 74 56 20 35Z" />
          <path className="art-tassel" d="M128 35v20" />
          <circle className="art-knot" cx="128" cy="60" r="4.5" />
          <path className="art-spark" d="M26 70v10M21 75h10" />
          <path className="art-spark" d="M140 66v9M135.5 70.5h9" />
        </svg>
      </section>

      {/* In the archive the verdicts come from the SNAPSHOT's recorded rules. */}
      {isHistorical ? <ArchivedNote onSwitchToLive={() => setSeason(LIVE_SEASON)} /> : null}

      {/* ----- Profile card + advanced filters (the component owns both
             surfaces, so there is no wrapper card around them) ----- */}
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

        </>
      )}
    </div>
  );
}
