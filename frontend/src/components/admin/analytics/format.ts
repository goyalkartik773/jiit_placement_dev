import type { AnalyticsFormat } from '../../../types/analytics.types';

/**
 * Value formatting for the Analytics dashboard.
 *
 * Every helper takes the SERVER's format tag or value — nothing here decides on
 * its own how a number should read, because the server already knows whether
 * GA4 returned a count, a 0..1 ratio or a duration in seconds. When a value is
 * absent the answer is an em dash, never a zero: a zero is a measurement, and
 * we do not have one.
 */

const EM_DASH = '—';

/** Thousands-separated integer, or "—" for anything that is not a finite number. */
export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EM_DASH;
  return Math.round(value).toLocaleString('en-IN');
}

/** 0..1 ratio → "62.0%". */
export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EM_DASH;
  return `${(value * 100).toFixed(1)}%`;
}

/** Seconds → "1m 35s" / "45s"; a fraction of a second reads as "< 1s". */
export function formatDuration(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value) || value < 0) return EM_DASH;
  const total = Math.round(value);
  if (total < 1) return '< 1s';
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  if (minutes === 0) return `${seconds}s`;
  if (minutes >= 60) {
    const hours = Math.floor(minutes / 60);
    return `${hours}h ${minutes % 60}m`;
  }
  return `${minutes}m ${seconds}s`;
}

/** Dispatch on the server-declared format tag. */
export function formatMetric(value: number | null | undefined, format: AnalyticsFormat): string {
  switch (format) {
    case 'percent':
      return formatPercent(value);
    case 'seconds':
      return formatDuration(value);
    default:
      return formatCount(value);
  }
}

export type DeltaDirection = 'up' | 'down' | 'flat';

export interface DeltaBadge {
  text: string;
  direction: DeltaDirection;
  /** False when GA4 gave no previous period — the UI must then hide the badge. */
  available: boolean;
}

/**
 * A comparison badge. `delta` is a relative fraction (0.142857 → "↑ 14.3%").
 * A null/undefined/non-finite delta means "no previous period to compare to",
 * which is reported as `available: false` so the card can print the context
 * line instead of an arrow — never a fabricated "+0.0%".
 */
export function formatDelta(delta: number | null | undefined): DeltaBadge {
  if (delta === null || delta === undefined || !Number.isFinite(delta)) {
    return { text: EM_DASH, direction: 'flat', available: false };
  }
  const percent = Math.abs(delta * 100);
  const rounded = percent < 0.1 ? '<0.1' : percent.toFixed(1);
  if (Math.abs(delta) < 0.0005) return { text: '0.0%', direction: 'flat', available: true };
  return {
    text: `${delta > 0 ? '↑' : '↓'} ${rounded}%`,
    direction: delta > 0 ? 'up' : 'down',
    available: true,
  };
}

/** `YYYY-MM-DD` → "8 Oct"; used for sparse x-axis labels. */
export function shortDate(isoDate: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (!match) return isoDate;
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const monthIndex = Number(match[2]) - 1;
  return `${Number(match[3])} ${months[monthIndex] ?? match[2]}`;
}

/** ISO timestamp → "8 Oct 2026, 06:30" (local time, never a fabricated stamp). */
export function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) return EM_DASH;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return EM_DASH;
  return parsed.toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/** Percent of a whole for share badges, given a 0..1 fraction. */
export function formatShare(share: number | null | undefined): string {
  if (share === null || share === undefined || !Number.isFinite(share)) return EM_DASH;
  const percent = share * 100;
  if (percent > 0 && percent < 1) return '<1%';
  return `${Math.round(percent)}%`;
}

export { EM_DASH };
