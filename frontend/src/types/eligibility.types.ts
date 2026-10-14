/**
 * Contract for GET /api/eligibility — the CGPA Eligibility Dashboard API.
 *
 * The verdicts (Eligible / Ineligible — two buckets, no third state) and the
 * reason for each are computed SERVER-SIDE by the independent eligibility
 * evaluator, so the UI only ever displays authoritative results. It never
 * re-derives a verdict itself.
 *
 * These types mirror backend/Services/Eligibility/EligibilityModels.cs.
 */

/** Why a job landed in its verdict bucket — rendered verbatim. */
export interface EligibilityReason {
  /** Grouping label, e.g. "eligibility marks", "eligible courses". */
  dimension: string;
  /** The explanation shown to the student. */
  detail: string;
}

/** One evaluated criterion (a single eligibility mark, or the course list). */
export interface EligibilityCriterion {
  /** "eligibility marks" | "eligible courses". */
  dimension: string;
  /** Requirement label, e.g. "CGPA ≥ 6", "Class X ≥ 60%". */
  description: string;
  /**
   * Pass       — requirement met.
   * Fail       — requirement not met (drives Ineligible).
   * NotApplicable — another qualification track (e.g. ITI) or not comparable;
   *                 informational only, never affects the verdict.
   */
  state: CriterionState;
  detail: string;
}

export type CriterionState = 'Pass' | 'Fail' | 'NotApplicable';

/** Mutually exclusive verdicts — there are exactly two. */
export type EligibilityVerdict = 'Eligible' | 'Ineligible';

/** Derived (documented) job type — there is no authoritative placementtype column. */
export type EligibilityJobType = 'Internship' | 'Full-time';

/** A job with its eligibility verdict computed for one student profile. */
export interface EligibleJob {
  /** Job id — used only to build the existing /jobs/:jobId details route. */
  id: string;
  company: string;
  jobProfile: string;
  /** Annual CTC in INR (rupees). null = not disclosed. */
  package: number | null;
  packageInfo: string;
  location: string;
  jobType: EligibilityJobType;
  verdict: EligibilityVerdict;
  /** The job's UG CGPA cutoff for display; null when none recorded.
   *  %-unit criteria are converted on the site's 10-point parallel scale. */
  cgpaCutoff: number | null;
  /** Display form, e.g. "≥ 6 CGPA" / "≥ 85% (≈ 8.5 CGPA)"; null when none. */
  cutoffDisplay: string | null;
  /** The job's recorded marks requirements that apply to this profile,
   *  e.g. ["CGPA ≥ 7", "Class X ≥ 60%"]; empty = none recorded. */
  requirements: string[];
  /** Every failing requirement (all of them for Ineligible jobs). */
  reasons: EligibilityReason[];
  /** Every recorded criterion with its evaluation — full audit trail. */
  criteria: EligibilityCriterion[];
}

/** GET /api/eligibility -> Data (the shared ApiEnvelope payload). */
export interface EligibilityData {
  cgpa: number | null;
  course: string | null;
  program: string | null;
  classX: number | null;
  classXII: number | null;
  /** Profile field only — the recorded criteria hold no gap-year rules, so
   *  it never changes a verdict (stated honestly in the UI). */
  gapYear: boolean | null;
  /** Server clock at the moment verdicts were computed. */
  generatedAt: string;
  /** Freshness: the newest updateddatetime across the evaluated jobs. */
  dataAsOf: string | null;
  jobs: EligibleJob[];
}
