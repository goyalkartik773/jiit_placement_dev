import { ApiError, getAuthJson } from './apiClient';
import { getAdminToken } from './adminService';
import type {
  AnalyticsBreakdown,
  AnalyticsOverview,
  AnalyticsQuery,
  AnalyticsRealtime,
  AnalyticsTimeseries,
  TrafficMetric,
} from '../types/analytics.types';

/**
 * Read-only client for the Admin Analytics API.
 *
 *   GET /api/admin/analytics/overview
 *   GET /api/admin/analytics/timeseries?metric=
 *   GET /api/admin/analytics/breakdown?dimension=&limit=
 *   GET /api/admin/analytics/realtime
 *
 * Every call carries the admin JWT exactly like the rest of the console; there
 * is no public analytics route. The GA4 service-account key never leaves the
 * server, so this module holds nothing more sensitive than the session token.
 *
 * Failure handling: a non-2xx (the backend answers 502 when GA4 refuses) is
 * already normalized to `ApiError` by `apiClient`. A 200 body with
 * `success: false` is turned into an `ApiError` here so every section reports
 * failure the same way. A 200 body with `enabled: false` is NOT an error — it
 * means analytics is not configured yet, and the page renders a setup state.
 */

/** Serialises the shared window + filters. Omitted keys become omitted params. */
function toQuery(query: AnalyticsQuery): string {
  const params = new URLSearchParams();
  if (query.from) params.set('from', query.from);
  if (query.to) params.set('to', query.to);
  if (query.device) params.set('device', query.device);
  if (query.country) params.set('country', query.country);
  if (query.source) params.set('source', query.source);
  if (query.page) params.set('page', query.page);
  const search = params.toString();
  return search ? `?${search}` : '';
}

/** Shared GET + envelope check. `enabled: false` passes through untouched. */
async function read<T extends { success: boolean }>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await getAuthJson<T>(path, { token: getAdminToken(), signal });

  if (!response.success) {
    throw new ApiError('The analytics service could not complete that request.');
  }

  return response;
}

/** KPI grid + the comparison window it was measured over. */
export function getAnalyticsOverview(query: AnalyticsQuery, signal?: AbortSignal): Promise<AnalyticsOverview> {
  return read<AnalyticsOverview>(`/api/admin/analytics/overview${toQuery(query)}`, signal);
}

/** Daily series for the chart's metric switcher. */
export function getAnalyticsTimeseries(
  query: AnalyticsQuery,
  metric: TrafficMetric,
  signal?: AbortSignal,
): Promise<AnalyticsTimeseries> {
  const base = toQuery(query);
  const separator = base ? '&' : '?';
  return read<AnalyticsTimeseries>(
    `/api/admin/analytics/timeseries${base}${separator}metric=${metric}`,
    signal,
  );
}

/** Ranked rows for Pages / Sources / Devices / Geography / Events. */
export function getAnalyticsBreakdown(
  query: AnalyticsQuery,
  dimension: 'device' | 'source' | 'country' | 'city' | 'page' | 'event',
  limit = 20,
  signal?: AbortSignal,
): Promise<AnalyticsBreakdown> {
  const base = toQuery(query);
  const separator = base ? '&' : '?';
  return read<AnalyticsBreakdown>(
    `/api/admin/analytics/breakdown${base}${separator}dimension=${dimension}&limit=${limit}`,
    signal,
  );
}

/** Trailing-30-minute activity. Polled on a timer, never opened by a user. */
export function getAnalyticsRealtime(signal?: AbortSignal): Promise<AnalyticsRealtime> {
  return read<AnalyticsRealtime>('/api/admin/analytics/realtime', signal);
}
