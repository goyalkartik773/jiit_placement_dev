import { getJson } from './apiClient';
import type { ApiEnvelope } from '../types/job.types';
import type { EligibilityData } from '../types/eligibility.types';

/**
 * Eligibility API service — the ONLY place that knows the eligibility path.
 *
 * GET /api/eligibility?cgpa&course&program&classx&classxii&gapyear
 *
 * Follows the exact envelope contract of jobService: the server returns
 * `{ status, Message, Data }` and every verdict + reason is computed there, so
 * this module never re-derives eligibility — it only transports it.
 */

/** The mandatory student profile — the page only calls the API when every
 *  field is filled, exactly as the server requires (any missing field = 400). */
export interface EligibilityParams {
  /** 0–10. */
  cgpa: number;
  /** Branch code (CSE / ECE / …), or the program itself for MCA. */
  course: string;
  /** B.Tech | Integrated | MTech | MCA. */
  program: string;
  /** Class X percentage, 0–100. */
  classx: number;
  /** Class XII percentage, 0–100. */
  classxii: number;
  /** Gap year after Class XII — profile field only (no recorded verdict effect). */
  gapyear: boolean;
}

/** Builds the query string for a complete profile (all fields always sent). */
function toQueryString(params: EligibilityParams): string {
  const query = new URLSearchParams();
  query.set('cgpa', String(params.cgpa));
  query.set('course', params.course);
  query.set('program', params.program);
  query.set('classx', String(params.classx));
  query.set('classxii', String(params.classxii));
  query.set('gapyear', params.gapyear ? 'true' : 'false');
  return `?${query.toString()}`;
}

/**
 * Evaluates every job against one complete student profile.
 *
 * Defensive against `Data = null` (the backend can legitimately return an
 * empty payload with status = true), so callers always receive a well-formed
 * object.
 */
export async function fetchEligibility(
  params: EligibilityParams,
  signal?: AbortSignal,
  season?: string,
): Promise<EligibilityData> {
  // Season is only ever ADDED when passed — the live request (no season)
  // stays byte-identical to the original API contract.
  const query = season?.trim() ? `?${toQueryString(params).slice(1)}&season=${encodeURIComponent(season.trim())}` : toQueryString(params);
  const envelope = await getJson<ApiEnvelope<EligibilityData>>(
    `/api/eligibility${query}`,
    { signal },
  );

  const data = envelope.Data;
  return {
    cgpa: typeof data?.cgpa === 'number' ? data.cgpa : null,
    course: data?.course ?? null,
    program: data?.program ?? null,
    classX: typeof data?.classX === 'number' ? data.classX : null,
    classXII: typeof data?.classXII === 'number' ? data.classXII : null,
    gapYear: typeof data?.gapYear === 'boolean' ? data.gapYear : null,
    generatedAt: data?.generatedAt ?? '',
    dataAsOf: data?.dataAsOf ?? null,
    jobs: Array.isArray(data?.jobs) ? data.jobs.filter((job) => job && typeof job === 'object') : [],
  };
}
