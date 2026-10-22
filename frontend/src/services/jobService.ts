import { getJson } from './apiClient';
import type {
  ApiEnvelope,
  JobDetail,
  JobDetailEnvelope,
  JobListParams,
  JobListItem,
  JobsListData,
} from '../types/job.types';

/**
 * Job API service — the ONLY place that knows job endpoint paths.
 *
 * GET /api/jobs?page&pageSize&company&search
 * GET /api/jobs/{id}
 */
export interface FetchedJobs {
  items: JobListItem[];
  totalCount: number;
  page: number;
  pageSize: number;
  totalPages: number;
}

function toPositiveInt(value: unknown, fallback: number): number {
  const n = Number(value);
  return Number.isFinite(n) && n >= 1 ? Math.floor(n) : fallback;
}

/** Fetches one page of jobs. Defensive against null/missing API fields. */
export async function fetchJobs(params: JobListParams = {}, signal?: AbortSignal): Promise<FetchedJobs> {
  const page = toPositiveInt(params.page, 1);
  const pageSize = toPositiveInt(params.pageSize, 20);

  const query = new URLSearchParams();
  query.set('page', String(page));
  query.set('pageSize', String(pageSize));
  if (params.company?.trim()) query.set('company', params.company.trim());
  if (params.search?.trim()) query.set('search', params.search.trim());
  // Season-aware reads: the param is only ever ADDED when a season is passed,
  // so the live request (no season) stays byte-identical to the original API.
  if (params.season?.trim()) query.set('season', params.season.trim());

  const envelope = await getJson<ApiEnvelope<JobsListData>>(`/api/jobs?${query.toString()}`, { signal });

  // The backend can return Data = null (empty table / no rows) with status = true.
  const data = envelope.Data;
  const items = Array.isArray(data?.Items) ? data.Items.filter((item) => item && typeof item === 'object') : [];

  const totalCount = toPositiveInt(data?.TotalCount, 0);
  const currentPage = toPositiveInt(data?.Page, page);
  const resolvedPageSize = toPositiveInt(data?.PageSize, pageSize);
  const totalPages = toPositiveInt(
    data?.TotalPages,
    Math.max(1, Math.ceil(totalCount / resolvedPageSize)),
  );

  return { items, totalCount, page: currentPage, pageSize: resolvedPageSize, totalPages };
}

/**
 * The API caps `pageSize` at 100, so one call cannot return the whole
 * catalogue once it passes 100 rows (it has: 105). The listing page needs the
 * COMPLETE set because its location/status/category/sort refinement runs
 * client-side — a partial set would make the counts it prints a lie, which is
 * exactly why the toolbar used to disable itself.
 *
 * Pages through the catalogue on one search term and returns the union. Bounded
 * at `MAX_JOB_PAGES` (100 × 10 = 1,000 jobs) so a pathologically large table
 * can never turn one navigation into a hundred requests; `complete` tells the
 * caller whether refinement may be trusted.
 */
const MAX_JOB_PAGES = 10;

export async function fetchAllJobs(params: JobListParams = {}, signal?: AbortSignal): Promise<FetchedJobs & { complete: boolean }> {
  const pageSize = 100; // the API's own ceiling — not a guess.
  const first = await fetchJobs({ ...params, page: 1, pageSize }, signal);

  if (first.totalPages <= 1) return { ...first, complete: true };

  const pages = Math.min(first.totalPages, MAX_JOB_PAGES);
  const items = [...first.items];
  for (let page = 2; page <= pages; page += 1) {
    if (signal?.aborted) break;
    const next = await fetchJobs({ ...params, page, pageSize }, signal);
    if (next.items.length === 0) break;
    items.push(...next.items);
  }

  return {
    items,
    totalCount: first.totalCount,
    page: 1,
    pageSize: first.pageSize,
    totalPages: first.totalPages,
    complete: first.totalPages <= pages,
  };
}

/**
 * Fetches the complete detail for one job.
 * Accepts the job UUID (or superset job identifier — both resolve server-side).
 * Throws ApiError(404) when the job does not exist.
 *
 * The optional season selects the catalogue (absent = live, unchanged);
 * in the archived season only snapshot ids resolve, so a live id answers 404
 * rather than leaking live data into the archive.
 */
export async function fetchJobDetail(jobId: string, signal?: AbortSignal, season?: string): Promise<JobDetail> {
  const query = season?.trim() ? `?season=${encodeURIComponent(season.trim())}` : '';
  const envelope = await getJson<ApiEnvelope<JobDetailEnvelope>>(
    `/api/jobs/${encodeURIComponent(jobId)}${query}`,
    { signal },
  );

  const inner = envelope.Data;
  if (!inner || inner.status !== 'SUCCESS' || !inner.data || typeof inner.data !== 'object') {
    throw new Error(inner?.message || envelope.Message || 'Job not found');
  }
  return inner.data;
}
