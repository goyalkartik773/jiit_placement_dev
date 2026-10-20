import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AdminLogin } from '../../components/admin/AdminLogin/AdminLogin';
import { clearAdminToken, getAdminToken } from '../../services/adminService';
import {
  getAnalyticsBreakdown,
  getAnalyticsOverview,
  getAnalyticsRealtime,
  getAnalyticsTimeseries,
} from '../../services/analyticsService';
import { useAnalyticsRealtime, useAnalyticsSection } from '../../hooks/useAnalyticsSection';
import {
  AnalyticsToolbar,
  type AnalyticsFilters,
  type SelectedRange,
} from '../../components/admin/analytics/AnalyticsToolbar';
import { KpiGrid } from '../../components/admin/analytics/KpiGrid';
import { RealtimePanel } from '../../components/admin/analytics/RealtimePanel';
import { TrafficChart } from '../../components/admin/analytics/TrafficChart';
import { RankedTable, type RankedColumn } from '../../components/admin/analytics/RankedTable';
import { formatCount, formatDuration, formatShare } from '../../components/admin/analytics/format';
import type { AnalyticsQuery, TrafficMetric } from '../../types/analytics.types';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './AdminAnalytics.scss';

/**
 * Admin → Analytics.
 *
 * A single, self-gating screen: it renders the existing admin sign-in when the
 * console session is absent, so the route is admin-only in the browser as well
 * as on the server (every endpoint it calls is `[Authorize]` on the backend).
 *
 * Data model: one request per section, all driven by one shared query object.
 * Changing the date range or a filter changes that object's identity, which
 * re-keys every hook and re-reads them in parallel — the screen can never show
 * the chart from one window and the table from another. Because each section
 * owns its loading, empty and error state, a GA4 failure on (say) Cities takes
 * down one panel with a Retry button and leaves the rest live.
 *
 * Nothing here is invented: values come from GA4, comparisons are omitted when
 * GA4 had no previous period, and the toolbar reports the timestamp of the last
 * successful read rather than a "just now" that might be false.
 */

const SELECTED_FILTERS: Omit<AnalyticsFilters, 'page'> = { device: '', country: '', source: '' };

/** Local-time `YYYY-MM-DD` for an offset from today (0 = today). */
function dayISO(offsetDays: number): string {
  const date = new Date();
  date.setHours(12, 0, 0, 0);
  date.setDate(date.getDate() + offsetDays);
  const year = date.getFullYear();
  const month = `${date.getMonth() + 1}`.padStart(2, '0');
  const day = `${date.getDate()}`.padStart(2, '0');
  return `${year}-${month}-${day}`;
}

/** Inclusive window length in days: 'today' is 1, '7' is 7, and so on. */
function rangeLength(range: SelectedRange): number {
  switch (range) {
    case 'today':
      return 1;
    case '7':
      return 7;
    case '90':
      return 90;
    default:
      return 30;
  }
}

/** Merge newly-seen labels into a sorted option list without ever shrinking it. */
function accumulate(previous: string[], incoming: string[]): string[] {
  let changed = false;
  const next = [...previous];
  for (const value of incoming) {
    if (value && !next.includes(value)) {
      next.push(value);
      changed = true;
    }
  }
  return changed ? next.sort((a, b) => a.localeCompare(b)) : previous;
}

export function AdminAnalytics() {
  useDocumentTitle('Admin Analytics');
  const [token, setToken] = useState<string | null>(() => getAdminToken());
  const [range, setRange] = useState<SelectedRange>('30');
  const [customFrom, setCustomFrom] = useState(() => dayISO(-29));
  const [customTo, setCustomTo] = useState(() => dayISO(0));
  const [filters, setFilters] = useState<Omit<AnalyticsFilters, 'page'>>(SELECTED_FILTERS);
  const [metric, setMetric] = useState<TrafficMetric>('users');

  // The free-text page filter is debounced so every keystroke does not become
  // a fresh GA4 round-trip; the value only enters the shared query once typing
  // has paused.
  const [pageInput, setPageInput] = useState('');
  const [pageFilter, setPageFilter] = useState('');
  useEffect(() => {
    const timer = window.setTimeout(() => setPageFilter(pageInput.trim()), 400);
    return () => window.clearTimeout(timer);
  }, [pageInput]);

  const handleUnauthorized = useCallback(() => {
    clearAdminToken();
    setToken(null);
  }, []);

  const query: AnalyticsQuery = useMemo(() => {
    const length = range === 'custom' ? null : rangeLength(range);
    return {
      from: range === 'custom' ? customFrom || undefined : dayISO(-(length! - 1)),
      to: range === 'custom' ? customTo || undefined : dayISO(0),
      device: filters.device || undefined,
      country: filters.country || undefined,
      source: filters.source || undefined,
      page: pageFilter || undefined,
    };
    // A fresh object identity whenever the window or a filter moves is exactly
    // what re-keys the section hooks below.
  }, [range, customFrom, customTo, filters, pageFilter]);

  const key = JSON.stringify(query);
  const enabled = token !== null;

  const overview = useAnalyticsSection(
    enabled,
    ({ signal }) => getAnalyticsOverview(query, signal),
    key,
    handleUnauthorized,
  );
  const traffic = useAnalyticsSection(
    enabled,
    ({ signal }) => getAnalyticsTimeseries(query, metric, signal),
    `${key}:${metric}`,
    handleUnauthorized,
  );
  const realtime = useAnalyticsRealtime(
    enabled,
    ({ signal }) => getAnalyticsRealtime(signal),
    30_000,
    handleUnauthorized,
  );

  const pages = useAnalyticsSection(
    enabled,
    ({ signal }) => getAnalyticsBreakdown(query, 'page', 20, signal),
    key,
    handleUnauthorized,
  );
  const sources = useAnalyticsSection(
    enabled,
    ({ signal }) => getAnalyticsBreakdown(query, 'source', 20, signal),
    key,
    handleUnauthorized,
  );
  const devices = useAnalyticsSection(
    enabled,
    ({ signal }) => getAnalyticsBreakdown(query, 'device', 10, signal),
    key,
    handleUnauthorized,
  );
  const countries = useAnalyticsSection(
    enabled,
    ({ signal }) => getAnalyticsBreakdown(query, 'country', 15, signal),
    key,
    handleUnauthorized,
  );
  const cities = useAnalyticsSection(
    enabled,
    ({ signal }) => getAnalyticsBreakdown(query, 'city', 15, signal),
    key,
    handleUnauthorized,
  );
  const events = useAnalyticsSection(
    enabled,
    ({ signal }) => getAnalyticsBreakdown(query, 'event', 15, signal),
    key,
    handleUnauthorized,
  );

  // Filter options come from rows GA4 has actually returned, and only ever grow
  // — otherwise narrowing Country to India would remove every other choice from
  // the dropdown and strand the user on a filter they cannot undo.
  const [countryOptions, setCountryOptions] = useState<string[]>([]);
  const [sourceOptions, setSourceOptions] = useState<string[]>([]);
  const countryRows = countries.data?.rows;
  const sourceRows = sources.data?.rows;
  useEffect(() => {
    if (countryRows) setCountryOptions((previous) => accumulate(previous, countryRows.map((row) => row.label)));
  }, [countryRows]);
  useEffect(() => {
    if (sourceRows) setSourceOptions((previous) => accumulate(previous, sourceRows.map((row) => row.label)));
  }, [sourceRows]);

  // "Refresh" re-reads every section. The reload callbacks live behind a ref so
  // the handler itself stays stable across renders while still firing the
  // current instances of all nine hooks.
  const reloadAllRef = useRef<() => void>(() => undefined);
  useEffect(() => {
    reloadAllRef.current = () => {
      overview.reload();
      traffic.reload();
      realtime.reload();
      pages.reload();
      sources.reload();
      devices.reload();
      countries.reload();
      cities.reload();
      events.reload();
    };
  });
  const refreshAll = useCallback(() => reloadAllRef.current(), []);

  const refreshing = overview.refreshing || traffic.refreshing || pages.refreshing;
  const updatedAt = overview.data?.generatedAt ?? null;

  const activeFilterCount =
    (['device', 'country', 'source'] as const).filter((name) => filters[name]).length + (pageFilter ? 1 : 0);

  if (!token) {
    return (
      <div className="page admin-page admin-analytics admin-analytics--gate">
        <AdminLogin onLogin={setToken} />
      </div>
    );
  }

  return (
    <div className="page admin-page admin-analytics">
      <section className="page-head admin-page__head">
        <div>
          <span className="eyebrow">Admin console</span>
          <h1>Analytics</h1>
          <p className="sub">
            Real Google Analytics 4 data for this deployment — never estimated, never sampled on our side. If a
            figure is missing it reads as an em dash.
          </p>
        </div>
      </section>

      <AnalyticsToolbar
        range={range}
        onRangeChange={setRange}
        customFrom={customFrom}
        customTo={customTo}
        onCustomChange={(from, to) => {
          setCustomFrom(from);
          setCustomTo(to);
        }}
        filters={{ ...filters, page: pageInput }}
        onFiltersChange={(next) => {
          setFilters({ device: next.device, country: next.country, source: next.source });
          setPageInput(next.page);
        }}
        countryOptions={countryOptions}
        sourceOptions={sourceOptions}
        onRefresh={refreshAll}
        refreshing={refreshing}
        updatedAt={updatedAt}
      />

      <p className="ax-context">
        Showing <strong>{query.from ?? '—'}</strong> to <strong>{query.to ?? '—'}</strong>
        {activeFilterCount > 0 ? ` · ${activeFilterCount} filter${activeFilterCount > 1 ? 's' : ''} applied` : ''}
      </p>

      <KpiGrid state={overview} />

      <div className="ax-split">
        <TrafficChart state={traffic} metric={metric} onMetricChange={setMetric} />
        <RealtimePanel state={realtime} />
      </div>

      <div className="ax-grid ax-grid--wide">
        <RankedTable
          title="Top Pages"
          description="Which pages this audience actually opened."
          labelHeader="Page"
          state={pages}
          columns={PAGE_COLUMNS}
        />
        <RankedTable
          title="Traffic Sources"
          description="How the audience arrived."
          labelHeader="Source"
          state={sources}
          columns={SOURCE_COLUMNS}
        />
      </div>

      <div className="ax-grid">
        <RankedTable
          title="Devices"
          description="Desktop, mobile and tablet split."
          labelHeader="Device"
          state={devices}
          columns={SOURCE_COLUMNS}
        />
        <RankedTable
          title="Audience — Countries"
          description="Where the audience is."
          labelHeader="Country"
          state={countries}
          columns={GEO_COLUMNS}
        />
        <RankedTable
          title="Audience — Cities"
          description="Finer detail, where GA4 reports a city."
          labelHeader="City"
          state={cities}
          columns={SHARE_COLUMNS}
        />
      </div>

      <RankedTable
        title="Top Events"
        description="Shown because event tracking is configured for this property."
        labelHeader="Event"
        state={events}
        columns={EVENT_COLUMNS}
        emptyTitle="No tracked events fired in this period."
        emptyDescription="Google Analytics 4 reported no events for this window."
      />
    </div>
  );
}

/** Column sets — pure, so they are declared once outside the component. */

const PAGE_COLUMNS: RankedColumn[] = [
  { id: 'views', label: 'Views', value: (row) => formatCount(row.views) },
  { id: 'users', label: 'Users', value: (row) => formatCount(row.users) },
  {
    id: 'engagement',
    label: 'Engagement',
    hint: 'Total engaged time spent on this page',
    value: (row) => formatDuration(row.engagementSeconds),
  },
];

const SOURCE_COLUMNS: RankedColumn[] = [
  { id: 'users', label: 'Users', value: (row) => formatCount(row.users) },
  { id: 'sessions', label: 'Sessions', value: (row) => formatCount(row.sessions) },
  { id: 'share', label: 'Share', value: (row) => formatShare(row.share) },
];

const GEO_COLUMNS: RankedColumn[] = [
  { id: 'users', label: 'Users', value: (row) => formatCount(row.users) },
  { id: 'views', label: 'Page Views', value: (row) => formatCount(row.views) },
  { id: 'share', label: 'Share', value: (row) => formatShare(row.share) },
];

const SHARE_COLUMNS: RankedColumn[] = [
  { id: 'users', label: 'Users', value: (row) => formatCount(row.users) },
  { id: 'share', label: 'Share', value: (row) => formatShare(row.share) },
];

const EVENT_COLUMNS: RankedColumn[] = [
  { id: 'count', label: 'Count', value: (row) => formatCount(row.count) },
  { id: 'users', label: 'Users', value: (row) => formatCount(row.users) },
  { id: 'share', label: 'Share', value: (row) => formatShare(row.share) },
];
