/**
 * Types for the Admin → Analytics dashboard (GA4 Data API, read-only).
 *
 * Every field here is mirrored from what `backend/Controllers/AnalyticsController.cs`
 * actually returns. `Program.cs` serializes with `PropertyNamingPolicy = null`
 * AND `WhenWritingNull`, which means:
 *
 *   - property names are camelCase because the DTOs annotate them explicitly;
 *   - a field the server could not compute is OMITTED, not `null`.
 *
 * That is why every optional field below is `field?: number | null`: absent and
 * null must both be handled. The UI renders either as "—" and never invents a
 * substitute value — see `formatMetric`/`formatDelta` in AdminAnalytics.
 */

/** How a KPI value should be rendered. Never guess: use the server's tag. */
export type AnalyticsFormat = 'number' | 'percent' | 'seconds';

/** One high-value KPI. `previous`/`delta` are omitted when no comparison exists. */
export interface AnalyticsKpi {
  key: string;
  label: string;
  value: number;
  previous?: number | null;
  /** Relative change vs the previous period, e.g. 0.142857 → "↑ 14.3%". */
  delta?: number | null;
  format: AnalyticsFormat;
}

export interface AnalyticsRange {
  from: string;
  to: string;
  previousFrom?: string;
  previousTo?: string;
}

/** GET /api/admin/analytics/overview */
export interface AnalyticsOverview {
  success: boolean;
  /** false → the server has no GA4 credentials configured; render setup state. */
  enabled: boolean;
  generatedAt?: string;
  range?: AnalyticsRange;
  kpis?: AnalyticsKpi[];
}

/** One day of a time series. `date` is `YYYY-MM-DD`. */
export interface AnalyticsPoint {
  date: string;
  value: number;
}

/** GET /api/admin/analytics/timeseries */
export interface AnalyticsTimeseries {
  success: boolean;
  enabled: boolean;
  generatedAt?: string;
  metric?: string;
  metricLabel?: string;
  points?: AnalyticsPoint[];
}

/**
 * One row of a `breakdown` response. Which fields are populated depends on the
 * dimension: `count` only for events, `engagementSeconds` only for pages,
 * `sessions` absent for pages/events. Absent = not measured, rendered "—".
 */
export interface AnalyticsRow {
  key: string;
  label: string;
  users?: number | null;
  sessions?: number | null;
  views?: number | null;
  count?: number | null;
  engagementSeconds?: number | null;
  /** Fraction of total users in this window, 0..1. */
  share?: number | null;
}

/** GET /api/admin/analytics/breakdown?dimension=device|source|country|city|page|event */
export interface AnalyticsBreakdown {
  success: boolean;
  enabled: boolean;
  generatedAt?: string;
  dimension?: string;
  rows?: AnalyticsRow[];
}

export interface AnalyticsRealtimeEntry {
  key: string;
  label: string;
  users?: number | null;
}

/**
 * GET /api/admin/analytics/realtime
 *
 * `windowMinutes` is the truth about what "live" means: GA4 realtime is a
 * trailing 30-minute window, NOT socket-level concurrent presence. The UI must
 * label it exactly as `label` says.
 *
 * The live breakdown is by country and device, not by page: the GA4 realtime
 * schema has no `pagePath` dimension (it answers
 * "Field pagePath is not a valid dimension"), so a "currently viewed pages"
 * list would have to be invented — and we do not invent.
 */
export interface AnalyticsRealtime {
  success: boolean;
  enabled: boolean;
  generatedAt?: string;
  activeUsers?: number;
  screenPageViews?: number;
  windowMinutes?: number;
  label?: string;
  countries?: AnalyticsRealtimeEntry[];
  devices?: AnalyticsRealtimeEntry[];
}

/** Shared query window + filters, serialised identically for every endpoint. */
export interface AnalyticsQuery {
  from?: string;
  to?: string;
  device?: string;
  country?: string;
  source?: string;
  page?: string;
}

/** The chart's metric switcher — keys match the backend's `metric` parameter. */
export type TrafficMetric = 'users' | 'sessions' | 'pageviews';

export const TRAFFIC_METRICS: { id: TrafficMetric; label: string }[] = [
  { id: 'users', label: 'Users' },
  { id: 'sessions', label: 'Sessions' },
  { id: 'pageviews', label: 'Page Views' },
];

/** Preset windows offered in the date-range control. */
export type RangeKey = 'today' | '7' | '30' | '90';

export interface RangeOption {
  id: RangeKey;
  label: string;
}

export const RANGE_OPTIONS: RangeOption[] = [
  { id: 'today', label: 'Today' },
  { id: '7', label: 'Last 7 days' },
  { id: '30', label: 'Last 30 days' },
  { id: '90', label: 'Last 90 days' },
];
