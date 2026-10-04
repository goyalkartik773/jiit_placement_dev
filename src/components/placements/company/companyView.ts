import { disclosedPackage } from '../../../hooks/usePlacementSummary';
import type { CompanyBreakdown, CompanyRole, CompanyRow, PlacedStudent } from '../../../types/dashboard.types';
import { formatDate, formatLpa } from '../../../utils/format';
import { advertisementsFor, roleKey } from '../../../utils/packageInfo';

/**
 * Every number this screen prints that is NOT a straight field copy.
 *
 * Pure functions only — no fetching, no React, no clock reads except where a
 * `now` is passed in — so the page stays a thin composition layer and the
 * derivations can be reasoned about on their own.
 *
 * RULES
 *  1. Nothing here invents a figure. Each one is a max, a count or a date
 *     taken from the company-wise row or from the roster the API returned.
 *  2. `placedstudents` is the authoritative head-count (the API resolves it
 *     per distinct company+student). The roster is never re-summed to answer
 *     the KPI — it exists only for the two things a row cannot say: WHEN an
 *     offer arrived and WHO it went to.
 *  3. Anything absent prints an em dash, never 0, never "null".
 */

/* -------------------------------------------------------------------------- */
/* Header + KPIs                                                               */
/* -------------------------------------------------------------------------- */

export interface CompanyKpiValues {
  /** Distinct students placed, straight from `row.placedstudents`. */
  placed: number;
  /** Highest disclosed CTC in INR (roles' `ctcmax` vs jobs' `package`). */
  highestCtc: number | null;
  /** `row.roles.length` — the distinct role levels this company offered. */
  rolesOffered: number;
  jobPostings: number;
  activeJobs: number;
  campuses: string[];
  /** "30 Sep 2026" of the newest offer, or null when nothing is recorded. */
  lastOffer: string | null;
}

export function companyKpis(row: CompanyRow): CompanyKpiValues {
  const roles = row.roles ?? [];
  const highest = disclosedPackage(row);

  const campuses = (row.campuses ?? [])
    .map((entry) => (entry.campus ?? '').trim())
    .filter((label, index, all) => label && all.indexOf(label) === index);

  return {
    placed: numberOrNull(row.placedstudents) ?? 0,
    highestCtc: highest > 0 ? highest : null,
    rolesOffered: roles.length,
    jobPostings: row.jobcount,
    activeJobs: row.activejobs,
    campuses,
    lastOffer: row.lastplacedat ? formatDate(row.lastplacedat) : null,
  };
}

/** Meta line under the company name: the distinct locations it posts for. */
export function companyLocations(row: CompanyRow): string[] {
  const seen: string[] = [];
  for (const job of row.jobs ?? []) {
    const value = (job.location ?? '').trim();
    if (value && !seen.includes(value)) seen.push(value);
  }
  return seen;
}

/** Factual status pill for the hero: hiring, or not. */
export function hiringState(row: CompanyRow): { label: string; active: boolean } {
  if (row.activejobs > 0) return { label: 'Active', active: true };
  if (row.jobcount > 0) return { label: 'Closed', active: false };
  return { label: 'No postings', active: false };
}

/* -------------------------------------------------------------------------- */
/* Roles + breakdowns                                                          */
/* -------------------------------------------------------------------------- */

/** Roles highest-first (the reading order of a performance chart). */
export function rankedRoles(row: CompanyRow): CompanyRole[] {
  return [...(row.roles ?? [])].sort(
    (a, b) => (b.students ?? 0) - (a.students ?? 0) || a.role.localeCompare(b.role),
  );
}

/** Branch / campus rows highest-first, dropping empty labels. */
export function rankedBreakdowns(row: CompanyRow, key: 'branch' | 'campus'): { label: string; students: number }[] {
  const source: CompanyBreakdown[] = key === 'branch' ? row.branches ?? [] : row.campuses ?? [];
  return source
    .map((entry) => ({ label: (entry[key] ?? '').trim() || 'Not stated', students: numberOrNull(entry.students) ?? 0 }))
    .sort((a, b) => b.students - a.students || a.label.localeCompare(b.label));
}

/**
 * Role -> the CTC this screen should print, as annual INR.
 *
 * Two sources, one precedence: the figure an OFFER actually carried
 * (`roles[].ctcmax`, i.e. `MAX(offers.ctc_total)` for that role) wins, and the
 * package the company's own POSTING publishes fills the hole.
 *
 * That second step matters because most congratulation mails name a role and
 * no number at all — 186 of 420 placed rows, and every Infosys L1 / L2 / L3
 * row — while the posting prices all three outright. One map, resolved once,
 * is what keeps the roles table and the student drill-down from ever printing
 * two different figures for the same seat.
 */
export function ctcByRole(row: CompanyRow): Map<string, number> {
  const out = new Map<string, number>();

  for (const [key, entry] of advertisementsFor(row.jobs)) {
    if (entry.total > 0) out.set(key, entry.total);
  }
  for (const role of row.roles ?? []) {
    if (typeof role.ctcmax === 'number' && role.ctcmax > 0) out.set(roleKey(role.role), role.ctcmax);
  }

  return out;
}

/* -------------------------------------------------------------------------- */
/* Student rows                                                                */
/* -------------------------------------------------------------------------- */

/**
 * The timestamp that describes the EVENT for a placement record.
 *
 * `placedat` is the sync stamp — every row in the corpus carries the moment
 * the offer-student import wrote it, so on its own it orders nothing.
 * `offerreceivedat` is when the offer actually arrived, and it is the only
 * date that varies. It falls back to `placedat` when a row predates it.
 */
export function activityDateOf(student: PlacedStudent): string | null {
  const offer = (student.offerreceivedat ?? '').trim();
  return offer || (student.placedat ?? '').trim() || null;
}

/** `YYYY-MM-DD` in the date's own local calendar (no UTC re-basing). */
export function dayKey(value: string | null): string | null {
  const date = value ? new Date(value) : null;
  if (!date || Number.isNaN(date.getTime())) return null;
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/**
 * Annual CTC for a student row: LPA first, raw mail text second, the resolved
 * figure for their role third, dash last.
 *
 * The third step exists because most congratulation mails list a role and no
 * number — 186 of the 420 placed rows carried no `ctc_total` — while the job
 * those students were hired against spells the package out. It is the SAME
 * figure the roles table prints for that seat (see `ctcByRole`), never a
 * second opinion, so the two sections cannot drift apart.
 */
export function studentCtc(student: PlacedStudent, ctcByRole?: Map<string, number> | null): string {
  const lpa = formatLpa(student.ctctotal);
  if (lpa) return `₹${lpa}`;
  const raw = (student.ctcraw ?? '').trim();
  if (raw) return raw;
  const posted = formatLpa(ctcByRole?.get(roleKey(studentRole(student))) ?? null);
  return posted ? `₹${posted}` : '—';
}

/** The student's role, canonical grouping key first (matches `roles[]`). */
export function studentRole(student: PlacedStudent): string {
  return (student.rolelevel ?? '').trim() || (student.role ?? '').trim() || '—';
}

export interface ActivityRow {
  id: string;
  name: string;
  rollno: string;
  branch: string;
  role: string;
  ctc: string;
  campus: string;
  /** Display value for the DATE & TIME column. */
  at: string;
  /** Sort key — the parsed activity timestamp. */
  time: number;
}

/** Recent activity, newest first; ties break on the student's name. */
export function activityRows(
  students: PlacedStudent[],
  limit?: number,
  ctcByRole?: Map<string, number> | null,
): ActivityRow[] {
  const rows = students
    .map((student) => {
      const at = activityDateOf(student);
      const time = at ? Date.parse(at) : Number.NaN;
      return {
        id: student.id,
        name: (student.studentname ?? '').trim() || 'Unnamed student',
        rollno: (student.rollno ?? '').trim(),
        branch: (student.branch ?? '').trim() || (student.branchfromroll ?? '').trim() || '—',
        role: studentRole(student),
        ctc: studentCtc(student, ctcByRole),
        campus: (student.campus ?? '').trim() || (student.campusfromroll ?? '').trim() || '—',
        at: at ? formatDate(at) : '—',
        time: Number.isNaN(time) ? 0 : time,
      };
    })
    .sort((a, b) => b.time - a.time || a.name.localeCompare(b.name));

  return limit === undefined ? rows : rows.slice(0, limit);
}

/**
 * Latest offer date per role, keyed by the canonical role level so the Roles
 * table can show a real date. Roles the roster never mentions (a 0-placed
 * level) return null and print an em dash rather than borrowing a sibling's.
 */
export function lastOfferByRole(students: PlacedStudent[]): Map<string, string> {
  const latest = new Map<string, { time: number; at: string }>();

  for (const student of students) {
    const role = studentRole(student);
    if (role === '—') continue;
    const at = activityDateOf(student);
    if (!at) continue;
    const time = Date.parse(at);
    if (Number.isNaN(time)) continue;

    // Keyed lower-cased so the lookup ignores the spelling an e-mail used;
    // the VALUE keeps the real timestamp, never a label.
    const key = role.toLowerCase();
    const current = latest.get(key);
    if (current === undefined || time > current.time) latest.set(key, { time, at });
  }

  const out = new Map<string, string>();
  for (const [key, entry] of latest) out.set(key, entry.at);
  return out;
}

/** Latest offer date for one role label (case-insensitive), or null. */
export function lastOfferFor(map: Map<string, string>, role: string): string | null {
  return map.get(role.trim().toLowerCase()) ?? null;
}

/* -------------------------------------------------------------------------- */
/* Timeline                                                                    */
/* -------------------------------------------------------------------------- */

export type TimelinePeriod = 'all' | '90' | '30';
export type TimelineGranularity = 'day' | 'week' | 'month';

export interface TimelineBucket {
  key: string;
  /** Axis label ("15 Sep" / "Sep 26"). */
  label: string;
  /** Anchor date of the bucket — the tooltip's real range start. */
  start: Date;
  students: number;
}

export interface Timeline {
  buckets: TimelineBucket[];
  granularity: TimelineGranularity;
  /** Students counted inside the current period. */
  total: number;
  /** Rows excluded by the period selector (0 when it is off). */
  excluded: number;
  period: TimelinePeriod;
}

export const PERIOD_LABEL: Record<TimelinePeriod, string> = {
  all: 'All time',
  '90': 'Last 90 days',
  '30': 'Last 30 days',
};

const DAY_MS = 86_400_000;

function pad(value: number): string {
  return value < 10 ? `0${value}` : String(value);
}

function startOfDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

/** Monday of the date's week — a stable, locale-independent week bucket. */
function startOfWeek(date: Date): Date {
  const day = startOfDay(date);
  const shift = (day.getDay() + 6) % 7; // Mon = 0 … Sun = 6
  return new Date(day.getTime() - shift * DAY_MS);
}

function startOfMonth(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}

function align(date: Date, granularity: TimelineGranularity): Date {
  if (granularity === 'week') return startOfWeek(date);
  if (granularity === 'month') return startOfMonth(date);
  return startOfDay(date);
}

function step(date: Date, granularity: TimelineGranularity): Date {
  if (granularity === 'week') return new Date(date.getTime() + 7 * DAY_MS);
  if (granularity === 'month') return new Date(date.getFullYear(), date.getMonth() + 1, 1);
  return new Date(date.getTime() + DAY_MS);
}

function axisLabel(date: Date, granularity: TimelineGranularity): string {
  if (granularity === 'month') {
    return new Intl.DateTimeFormat('en-IN', { month: 'short', year: '2-digit' }).format(date);
  }
  return new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short' }).format(date);
}

function fullLabel(date: Date, granularity: TimelineGranularity): string {
  if (granularity === 'week') {
    const end = new Date(date.getTime() + 6 * DAY_MS);
    return `${formatDate(date.toISOString())} – ${formatDate(end.toISOString())}`;
  }
  if (granularity === 'month') {
    return new Intl.DateTimeFormat('en-IN', { month: 'long', year: 'numeric' }).format(date);
  }
  return formatDate(date.toISOString());
}

/**
 * Daily / weekly / monthly buckets over the offer activity of one company.
 *
 * The granularity follows the SPAN, not a fixed rule: 5 offer days for
 * Infosys reads as a day chart, while a two-year company collapses to months
 * so 700 bars never have to share the axis.
 */
export function buildTimeline(students: PlacedStudent[], period: TimelinePeriod, now: Date): Timeline {
  const dated: { time: number; date: Date }[] = [];
  for (const student of students) {
    const at = activityDateOf(student);
    if (!at) continue;
    const time = Date.parse(at);
    if (Number.isNaN(time)) continue;
    dated.push({ time, date: new Date(time) });
  }

  if (dated.length === 0) {
    return { buckets: [], granularity: 'day', total: 0, excluded: 0, period };
  }

  let excluded = 0;
  let selected = dated;
  if (period !== 'all') {
    const cutoff = now.getTime() - Number(period) * DAY_MS;
    selected = dated.filter((entry) => entry.time >= cutoff);
    excluded = dated.length - selected.length;
  }

  if (selected.length === 0) {
    return { buckets: [], granularity: 'day', total: 0, excluded, period };
  }

  let min = selected[0].date;
  let max = selected[0].date;
  for (const entry of selected) {
    if (entry.time < min.getTime()) min = entry.date;
    if (entry.time > max.getTime()) max = entry.date;
  }

  const spanDays = Math.round((startOfDay(max).getTime() - startOfDay(min).getTime()) / DAY_MS) + 1;
  const granularity: TimelineGranularity = spanDays <= 45 ? 'day' : spanDays <= 240 ? 'week' : 'month';

  const counts = new Map<string, number>();
  for (const entry of selected) {
    const anchor = align(entry.date, granularity);
    const key = `${anchor.getFullYear()}-${pad(anchor.getMonth() + 1)}-${pad(anchor.getDate())}`;
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }

  const buckets: TimelineBucket[] = [];
  let cursor = align(min, granularity);
  const last = align(max, granularity);
  // 400 is ~7 years of weeks: a hard ceiling against a pathological feed.
  while (cursor.getTime() <= last.getTime() && buckets.length < 400) {
    const key = `${cursor.getFullYear()}-${pad(cursor.getMonth() + 1)}-${pad(cursor.getDate())}`;
    buckets.push({
      key,
      label: axisLabel(cursor, granularity),
      start: new Date(cursor),
      students: counts.get(key) ?? 0,
    });
    cursor = step(cursor, granularity);
  }

  return {
    buckets,
    granularity,
    total: selected.length,
    excluded,
    period,
  };
}

/** Tooltip for one bucket: "15 Sep 2026 – 16 Sep 2026 · 12 offers". */
export function bucketTooltip(bucket: TimelineBucket, granularity: TimelineGranularity): string {
  const noun = bucket.students === 1 ? 'offer' : 'offers';
  return `${fullLabel(bucket.start, granularity)} · ${bucket.students} ${noun}`;
}

/* -------------------------------------------------------------------------- */
/* Small shared helpers                                                        */
/* -------------------------------------------------------------------------- */

function numberOrNull(value: unknown): number | null {
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

/** Share of the total, rounded — used by the inline bars in the tables. */
export function shareOf(value: number, total: number): number {
  if (total <= 0 || value <= 0) return 0;
  return Math.max(2, Math.round((value / total) * 100));
}
