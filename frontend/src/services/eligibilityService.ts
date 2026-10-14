import { getJson } from './apiClient';
import type { ApiEnvelope } from '../types/job.types';
import type { EligibilityData } from '../types/eligibility.types';

/**
 * Eligibility API service — the ONLY place that knows the eligibility path.
 *
 * GET /api/eligibility?cgpa&course&program
 *
 * Follows the exact envelope contract of jobService: the server returns
 * `{ status, Message, Data }` and every verdict + reason is computed there, so
 * this module never re-derives eligibility — it only transports it.
 */

export interface EligibilityParams {
  /** 0–10. Omit to fetch without CGPA evaluation (everything Unresolved). */
  cgpa?: number | null;
  /** Canonical branch (CSE / ECE / IT / …) or a verbatim course. */
  course?: string | null;
  /** Optional program (B.Tech / Integrated / MTech / MCA). */
  program?: string | null;
}

/**
 * Builds the query string. Empty/invalid values are omitted rather than sent
 * as `cgpa=NaN` or `course=` — the server treats absent input as "not provided"
 * and answers Unresolved instead of guessing.
 */
function toQueryString(params: EligibilityParams): string {
  const query = new URLSearchParams();

  if (typeof params.cgpa === 'number' && Number.isFinite(params.cgpa)) {
    query.set('cgpa', String(params.cgpa));
  }
  if (params.course?.trim()) query.set('course', params.course.trim());
  if (params.program?.trim()) query.set('program', params.program.trim());

  const s = query.toString();
  return s ? `?${s}` : '';
}

/**
 * Evaluates every job against one student profile.
 *
 * Defensive against `Data = null` (the backend can legitimately return an empty
 * payload with status = true), so callers always receive a well-formed object.
 */
export async function fetchEligibility(
  params: EligibilityParams = {},
  signal?: AbortSignal,
): Promise<EligibilityData> {
  const envelope = await getJson<ApiEnvelope<EligibilityData>>(
    `/api/eligibility${toQueryString(params)}`,
    { signal },
  );

  const data = envelope.Data;
  return {
    cgpa: typeof data?.cgpa === 'number' ? data.cgpa : null,
    course: data?.course ?? null,
    generatedAt: data?.generatedAt ?? '',
    dataAsOf: data?.dataAsOf ?? null,
    jobs: Array.isArray(data?.jobs) ? data.jobs.filter((job) => job && typeof job === 'object') : [],
  };
}
