/**
 * Contract for GET /api/eligibility — the CGPA Eligibility Dashboard API.
 *
 * The verdicts (Eligible / Ineligible / Unresolved) and the reason for each are
 * computed SERVER-SIDE by the independent eligibility evaluator, so the UI only
 * ever displays authoritative results. It never re-derives a verdict itself.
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
  /** Human label, e.g. "UG CGPA ≥ 6". */
  description: string;
  /**
   * Pass | Fail | MissingInput | MissingData | Unevaluable | NotApplicable.
   * Fail ⇒ Ineligible; any of MissingInput/MissingData/Unevaluable ⇒ Unresolved.
   */
  state: CriterionState;
  detail: string;
}

export type CriterionState =
  | 'Pass'
  | 'Fail'
  | 'MissingInput'
  | 'MissingData'
  | 'Unevaluable'
  | 'NotApplicable';

/** Mutually exclusive buckets. */
export type EligibilityVerdict = 'Eligible' | 'Ineligible' | 'Unresolved';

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
  deadline: string | null;
  status: string;
  jobType: EligibilityJobType;
  verdict: EligibilityVerdict;
  /** Whether the application window is still open (status + deadline). */
  isOpen: boolean;
  openDetail: string;
  /** The job's UG CGPA cutoff for display; null when none recorded. */
  cgpaCutoff: number | null;
  /** Display form, e.g. "≥ 6 CGPA"; null when none recorded. */
  cutoffDisplay: string | null;
  reasons: EligibilityReason[];
  criteria: EligibilityCriterion[];
}

/** GET /api/eligibility -> Data (the shared ApiEnvelope payload). */
export interface EligibilityData {
  cgpa: number | null;
  course: string | null;
  /** Server clock at the moment verdicts were computed. */
  generatedAt: string;
  /** Freshness: the newest updateddatetime across the evaluated jobs. */
  dataAsOf: string | null;
  jobs: EligibleJob[];
}
