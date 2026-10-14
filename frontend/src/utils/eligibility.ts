import type {
  EligibilityCriterion,
  EligibleJob,
  EligibilityJobType,
  EligibilityVerdict,
} from '../types/eligibility.types';

/**
 * Client-side refinement for the eligibility dashboard.
 *
 * Division of labour (deliberate):
 *   * The SERVER computes each job's verdict (Eligible / Ineligible /
 *     Unresolved) and its reasons — the UI never re-derives eligibility.
 *   * THIS module applies only PRESENTATION filters (job type, drive status,
 *     package range, cutoff/verified toggles) and derives the summary counts
 *     from the SAME filtered array it returns, so every number on screen
 *     reconciles with the rows beneath it by construction.
 *
 * Pure functions, no React — unit-testable.
 */

/** Drive status options — "Upcoming" is omitted: no authoritative signal exists
 *  in the data (every row is status='Active'), so it is not fabricated. */
export type DriveStatusFilter = 'all' | 'active' | 'closed';

export type JobTypeFilter = 'all' | 'full-time' | 'internship';

export const VERDICT_ORDER: EligibilityVerdict[] = ['Eligible', 'Unresolved', 'Ineligible'];

export interface EligibilityFilters {
  jobType: JobTypeFilter;
  status: DriveStatusFilter;
  /** Annual CTC in INR; null = no lower bound. */
  minPackage: number | null;
  /** Annual CTC in INR; null = no upper bound. */
  maxPackage: number | null;
  /** When true, jobs with no recorded CGPA cutoff are kept (default). */
  includeNoCutoff: boolean;
  /** When true, only fully-verified verdicts (every criterion evaluated) show. */
  verifiedOnly: boolean;
}

export const DEFAULT_ELIGIBILITY_FILTERS: EligibilityFilters = {
  jobType: 'all',
  status: 'active',
  minPackage: null,
  maxPackage: null,
  includeNoCutoff: true,
  verifiedOnly: false,
};

export function hasActiveEligibilityFilters(filters: EligibilityFilters): boolean {
  return (
    filters.jobType !== DEFAULT_ELIGIBILITY_FILTERS.jobType ||
    filters.status !== DEFAULT_ELIGIBILITY_FILTERS.status ||
    filters.minPackage !== DEFAULT_ELIGIBILITY_FILTERS.minPackage ||
    filters.maxPackage !== DEFAULT_ELIGIBILITY_FILTERS.maxPackage ||
    filters.includeNoCutoff !== DEFAULT_ELIGIBILITY_FILTERS.includeNoCutoff ||
    filters.verifiedOnly !== DEFAULT_ELIGIBILITY_FILTERS.verifiedOnly
  );
}

/** A verdict is "verified" when every criterion was actually evaluated — no
 *  MissingInput / MissingData / Unevaluable blocking state. */
export function isVerified(job: EligibleJob): boolean {
  return !job.criteria.some(
    (c: EligibilityCriterion) =>
      c.state === 'MissingInput' || c.state === 'MissingData' || c.state === 'Unevaluable',
  );
}

/** Has a recorded CGPA cutoff (>0). `0` and null both read as "no bar / none". */
export function hasCutoff(job: EligibleJob): boolean {
  return job.cgpaCutoff !== null && job.cgpaCutoff > 0;
}

/**
 * Applies the presentation filters. Returns the rows that should be visible.
 * The caller derives summary counts from this SAME result, guaranteeing the
 * cards and the table always agree.
 */
export function applyEligibilityFilters(
  jobs: EligibleJob[],
  filters: EligibilityFilters,
): EligibleJob[] {
  return jobs.filter((job) => {
    // Job type (derived from placementcategory/jobprofile text).
    if (filters.jobType !== 'all') {
      const wanted: EligibilityJobType =
        filters.jobType === 'internship' ? 'Internship' : 'Full-time';
      if (job.jobType !== wanted) return false;
    }

    // Drive status.
    if (filters.status === 'active' && !job.isOpen) return false;
    if (filters.status === 'closed' && job.isOpen) return false;

    // Package range — jobs without a disclosed package are excluded only when a
    // bound is actually set, so "no bound" keeps them (never invents a value).
    const pkg = job.package;
    const disclosed = pkg !== null && Number.isFinite(pkg) && pkg > 0;
    if (filters.minPackage !== null || filters.maxPackage !== null) {
      if (!disclosed) return false;
      if (filters.minPackage !== null && pkg < filters.minPackage) return false;
      if (filters.maxPackage !== null && pkg > filters.maxPackage) return false;
    }

    // Include / hide jobs with no recorded CGPA cutoff.
    if (!filters.includeNoCutoff && !hasCutoff(job)) return false;

    // Verified-only.
    if (filters.verifiedOnly && !isVerified(job)) return false;

    return true;
  });
}

/** Summary counts for a set of jobs, at BOTH levels. */
export interface EligibilitySummary {
  companies: {
    eligible: number;
    ineligible: number;
    unresolved: number;
    total: number;
  };
  jobs: {
    eligible: number;
    ineligible: number;
    unresolved: number;
    total: number;
  };
}

/**
 * Company-level aggregation (documented rule): a company is counted under a
 * bucket by its BEST opening, with precedence Eligible > Unresolved >
 * Ineligible — i.e. "at least one active opening is eligible". Each distinct
 * company is counted exactly once, so company counts never exceed job counts.
 */
export function summarizeEligibility(jobs: EligibleJob[]): EligibilitySummary {
  const jobCounts = { eligible: 0, ineligible: 0, unresolved: 0, total: jobs.length };

  const bestByCompany = new Map<string, EligibilityVerdict>();
  for (const job of jobs) {
    if (job.verdict === 'Eligible') jobCounts.eligible += 1;
    else if (job.verdict === 'Ineligible') jobCounts.ineligible += 1;
    else jobCounts.unresolved += 1;

    const name = job.company.trim() || '(unknown)';
    const existing = bestByCompany.get(name);
    if (existing === undefined || rank(job.verdict) < rank(existing)) {
      bestByCompany.set(name, job.verdict);
    }
  }

  const companyCounts = { eligible: 0, ineligible: 0, unresolved: 0, total: bestByCompany.size };
  for (const verdict of bestByCompany.values()) {
    if (verdict === 'Eligible') companyCounts.eligible += 1;
    else if (verdict === 'Ineligible') companyCounts.ineligible += 1;
    else companyCounts.unresolved += 1;
  }

  return { companies: companyCounts, jobs: jobCounts };
}

/** Lower rank = better verdict (Eligible wins a multi-opening company). */
function rank(verdict: EligibilityVerdict): number {
  switch (verdict) {
    case 'Eligible':
      return 0;
    case 'Unresolved':
      return 1;
    default:
      return 2;
  }
}

/** Tab keys: the three mutually-exclusive verdicts plus "all". */
export type EligibilityTab = 'all' | 'Eligible' | 'Ineligible' | 'Unresolved';

export const ELIGIBILITY_TABS: { key: EligibilityTab; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'Eligible', label: 'Eligible' },
  { key: 'Ineligible', label: 'Not eligible' },
  { key: 'Unresolved', label: 'Unresolved' },
];

export function filterByTab(jobs: EligibleJob[], tab: EligibilityTab): EligibleJob[] {
  if (tab === 'all') return jobs;
  return jobs.filter((job) => job.verdict === tab);
}

/** Verdict → Badge tone + short label, reusing the app's BadgeTone vocabulary. */
export function verdictTone(verdict: EligibilityVerdict): 'success' | 'danger' | 'warning' {
  if (verdict === 'Eligible') return 'success';
  if (verdict === 'Ineligible') return 'danger';
  return 'warning';
}

export function verdictLabel(verdict: EligibilityVerdict): string {
  if (verdict === 'Ineligible') return 'Not eligible';
  return verdict;
}

/** Stable sort: Eligible first, then Unresolved, then Ineligible; package desc. */
export function sortForDisplay(jobs: EligibleJob[]): EligibleJob[] {
  return [...jobs].sort((a, b) => {
    const diff = rank(a.verdict) - rank(b.verdict);
    if (diff !== 0) return diff;
    return (b.package ?? 0) - (a.package ?? 0);
  });
}
