import { Button } from '../../common/Button/Button';
import { Icon } from '../../common/Icon/Icon';
import { EM_DASH, formatTimestamp } from './format';
import type { RangeKey } from '../../../types/analytics.types';
import { RANGE_OPTIONS } from '../../../types/analytics.types';

export type SelectedRange = RangeKey | 'custom';

export interface AnalyticsFilters {
  device: string;
  country: string;
  source: string;
  page: string;
}

interface ToolbarProps {
  range: SelectedRange;
  onRangeChange: (range: SelectedRange) => void;
  customFrom: string;
  customTo: string;
  onCustomChange: (from: string, to: string) => void;
  filters: AnalyticsFilters;
  onFiltersChange: (filters: AnalyticsFilters) => void;
  /** Device options are fixed GA4 values; country/source grow as rows arrive. */
  countryOptions: string[];
  sourceOptions: string[];
  onRefresh: () => void;
  refreshing: boolean;
  /** ISO timestamp of the last successful overview read — never a guess. */
  updatedAt: string | null;
}

/**
 * The single control strip: date range, global filters, refresh, last-updated.
 *
 * Everything on this toolbar changes one shared query, so every section on the
 * screen re-reads together — a filter can never leave the chart on last week's
 * data while the table shows this week's. Options for Country and Source come
 * from rows GA4 has actually returned, accumulated across fetches so narrowing
 * one filter never removes the ability to clear it.
 */
export function AnalyticsToolbar({
  range,
  onRangeChange,
  customFrom,
  customTo,
  onCustomChange,
  filters,
  onFiltersChange,
  countryOptions,
  sourceOptions,
  onRefresh,
  refreshing,
  updatedAt,
}: ToolbarProps) {
  const activeFilters = ['device', 'country', 'source', 'page'].filter((key) => filters[key as keyof AnalyticsFilters]);
  const hasActiveFilters = activeFilters.length > 0;

  return (
    <div className="ax-toolbar">
      <div className="ax-toolbar__row">
        <div className="ax-rangebar" role="group" aria-label="Date range">
          {RANGE_OPTIONS.map((option) => (
            <button
              key={option.id}
              type="button"
              className={`ax-rangebar__btn${range === option.id ? ' is-active' : ''}`}
              aria-pressed={range === option.id}
              onClick={() => onRangeChange(option.id)}
            >
              {option.label}
            </button>
          ))}
          <button
            type="button"
            className={`ax-rangebar__btn${range === 'custom' ? ' is-active' : ''}`}
            aria-pressed={range === 'custom'}
            onClick={() => onRangeChange('custom')}
          >
            Custom
          </button>
        </div>

        <div className="ax-toolbar__meta">
          <span className="ax-toolbar__updated">
            Last updated {updatedAt ? formatTimestamp(updatedAt) : EM_DASH}
          </span>
          <Button
            variant="soft"
            size="sm"
            icon="refresh"
            loading={refreshing}
            onClick={onRefresh}
            title="Re-read every section from Google Analytics 4"
          >
            Refresh
          </Button>
        </div>
      </div>

      {range === 'custom' ? (
        <div className="ax-toolbar__row ax-toolbar__row--wrap">
          <label className="ax-field">
            <span className="ax-field__label">From</span>
            <input
              type="date"
              className="ax-field__input"
              value={customFrom}
              max={customTo || undefined}
              onChange={(event) => onCustomChange(event.target.value, customTo)}
            />
          </label>
          <label className="ax-field">
            <span className="ax-field__label">To</span>
            <input
              type="date"
              className="ax-field__input"
              value={customTo}
              min={customFrom || undefined}
              onChange={(event) => onCustomChange(customFrom, event.target.value)}
            />
          </label>
        </div>
      ) : null}

      <div className="ax-toolbar__row ax-toolbar__row--wrap">
        <label className="ax-field">
          <span className="ax-field__label">Device</span>
          <select
            className="ax-field__input"
            value={filters.device}
            onChange={(event) => onFiltersChange({ ...filters, device: event.target.value })}
          >
            <option value="">All devices</option>
            <option value="Mobile">Mobile</option>
            <option value="Desktop">Desktop</option>
            <option value="Tablet">Tablet</option>
          </select>
        </label>

        <label className="ax-field">
          <span className="ax-field__label">Traffic source</span>
          <select
            className="ax-field__input"
            value={filters.source}
            onChange={(event) => onFiltersChange({ ...filters, source: event.target.value })}
          >
            <option value="">All sources</option>
            {sourceOptions.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>

        <label className="ax-field">
          <span className="ax-field__label">Country</span>
          <select
            className="ax-field__input"
            value={filters.country}
            onChange={(event) => onFiltersChange({ ...filters, country: event.target.value })}
          >
            <option value="">All countries</option>
            {countryOptions.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>

        <label className="ax-field ax-field--grow">
          <span className="ax-field__label">Page path contains</span>
          <span className="ax-field__withIcon">
            <Icon name="search" size={15} className="ax-field__icon" />
            <input
              type="search"
              className="ax-field__input"
              placeholder="/jobs"
              value={filters.page}
              onChange={(event) => onFiltersChange({ ...filters, page: event.target.value })}
            />
          </span>
        </label>

        {hasActiveFilters ? (
          <button
            type="button"
            className="ax-clear"
            onClick={() => onFiltersChange({ device: '', country: '', source: '', page: '' })}
          >
            Clear {activeFilters.length} filter{activeFilters.length > 1 ? 's' : ''}
          </button>
        ) : null}
      </div>
    </div>
  );
}
