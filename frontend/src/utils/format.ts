/** Formatting helpers — all inputs come straight from the backend contract. */

const dateFormatter = new Intl.DateTimeFormat('en-IN', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
});

const dateTimeFormatter = new Intl.DateTimeFormat('en-IN', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
});

const currencyFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
});

function parseDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** "20 Sep 2026" — returns "—" for null/invalid dates. */
export function formatDate(value: string | null | undefined): string {
  const date = parseDate(value);
  return date ? dateFormatter.format(date) : '—';
}

/** "20 Sep 2026, 15:55" — returns "—" for null/invalid dates. */
export function formatDateTime(value: string | null | undefined): string {
  const date = parseDate(value);
  return date ? dateTimeFormatter.format(date) : '—';
}

/** Relative label like "2 days ago"; returns null when the date is unknown. */
export function formatRelative(value: string | null | undefined): string | null {
  const date = parseDate(value);
  if (!date) return null;

  const diffMs = date.getTime() - Date.now();
  const absMs = Math.abs(diffMs);
  const rtf = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
  const minutes = Math.round(absMs / 60_000);

  if (minutes < 1) return rtf.format(Math.sign(diffMs) * 0, 'minute');
  if (minutes < 60) return rtf.format(Math.sign(diffMs) * minutes, 'minute');
  const hours = Math.round(minutes / 60);
  if (hours < 24) return rtf.format(Math.sign(diffMs) * hours, 'hour');
  const days = Math.round(hours / 24);
  if (days < 30) return rtf.format(Math.sign(diffMs) * days, 'day');
  const months = Math.round(days / 30);
  if (months < 12) return rtf.format(Math.sign(diffMs) * months, 'month');
  return rtf.format(Math.sign(diffMs) * Math.round(months / 12), 'year');
}

export function isPast(value: string | null | undefined): boolean {
  const date = parseDate(value);
  return date ? date.getTime() < Date.now() : false;
}

/**
 * True when `value` landed today or yesterday (local calendar days).
 * Used for the "recently updated" cue on a notice - a relative string like
 * "yesterday" is not enough, because formatRelative() also answers for older
 * dates and we only want the fresh ones.
 */
export function isTodayOrYesterday(value: string | null | undefined): boolean {
  const date = parseDate(value);
  if (!date) return false;
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const that = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  const days = Math.round((today - that) / 86_400_000);
  return days === 0 || days === 1;
}

/** ₹10,00,000 — returns null when package is missing/zero. */
export function formatINR(value: number | null | undefined): string | null {
  if (value === null || value === undefined || !Number.isFinite(value) || value <= 0) return null;
  return currencyFormatter.format(value);
}

/** "10 LPA" derived from INR (backend: 8 LPA = 800000). Null when unknown. */
export function formatLpa(value: number | null | undefined): string | null {
  const figure = lpaFigure(value);
  return figure === null ? null : `${figure} LPA`;
}

/**
 * Verified monthly-stipend exceptions to the `package` column's annual-CTC
 * convention.
 *
 * These internship postings store a MONTHLY stipend in the raw-rupees
 * `package` column, so the generic formatter's "₹X LPA" reading is wrong.
 * Evidence, per entry:
 *   - Amazon SDE Intern: `packageinfo` states it outright — "Stipend during
 *     six months internship: INR 1,10,000 PM" (July26-Dec26) and INR 1,30,000 PM
 *     (Jan2027-June2027, listed 22 Oct 2026). Its sibling Non-SDE rows sit
 *     in the same programme and scale.
 *   - eightfold.ai / Trilogy / Booking Holdings / Buyhatke / Cadence /
 *     STMicroelectronics: no `packageinfo`, but the figures (₹40k–₹1.5L as
 *     plain rupees) have no coherent annual reading — the lowest ANNUAL
 *     packages elsewhere in the data are in lakhs.
 *
 * Counter-evidence matters too: HCLTech's "GET Intern" stores 450000, which
 * is NOT a monthly figure — its packageinfo reads "Stipend offered during
 * the internship: INR 15000 pm" and "4.5 LPA" for the post-PPO full-time
 * role. It is deliberately NOT in this set. Never infer membership from the
 * package size or the word "intern" alone; verify the posting first.
 */
const MONTHLY_STIPEND_POSTINGS = new Set([
  'eightfold.ai|agentic ai - engineering intern',
  'amazon|sde intern july26-dec26',
  'amazon|sde intern jan2027-june2027',
  'amazon|non sde intern july26-dec26',
  'amazon|non sde intern jan-jun2027',
  'booking holdings|intern',
  'trilogy innovations|sde intern',
  'buyhatke internet private limited|campus ambassador - buyhatke nextgen 2026',
  'cadence|intern',
  'stmicroelectronics|intern',
]);

/** True only for the postings listed in `MONTHLY_STIPEND_POSTINGS` above. */
export function isMonthlyStipendPosting(
  company?: string | null,
  jobProfile?: string | null,
): boolean {
  if (!company || !jobProfile) return false;
  return MONTHLY_STIPEND_POSTINGS.has(`${company.trim().toLowerCase()}|${jobProfile.trim().toLowerCase()}`);
}

/**
 * The wording for a verified stipend posting: "₹1.5 L /month" at ₹1 lakh
 * and above, "₹75K /month" below it — "₹0.75 L /month" would be unreadable.
 * Null when the figure is missing/zero, same rule as `lpaFigure`.
 */
export function monthlyStipendLabel(value: number | null | undefined): string | null {
  if (value === null || value === undefined || !Number.isFinite(value) || value <= 0) return null;
  return value >= 100_000 ? `₹${lpaFigure(value)} L /month` : `₹${Math.round(value / 1000)}K /month`;
}

/**
 * The bare figure behind `formatLpa` — "11.67", no unit. Lets a stat tile
 * print the unit as its own smaller, muted span so the big number can never
 * wrap onto a second line. Same rounding as `formatLpa`, so the two never
 * disagree.
 */
export function lpaFigure(value: number | null | undefined): string | null {
  if (value === null || value === undefined || !Number.isFinite(value) || value <= 0) return null;
  const lpa = value / 100_000;
  return String(Math.round(lpa * 100) / 100);
}

/** Human file size: 75.7 KB */
export function formatBytes(bytes: number | null | undefined): string | null {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes) || bytes <= 0) return null;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  let index = 0;
  let value = bytes;
  while (value >= 1024 && index < sizes.length - 1) {
    value /= 1024;
    index += 1;
  }
  return `${Math.round(value * 10) / 10} ${sizes[index]}`;
}

/** Short file-type label from a MIME type: "application/pdf" -> "PDF". */
export function fileTypeLabel(contentType: string | null | undefined): string {
  if (!contentType) return 'FILE';
  const mime = contentType.toLowerCase().split(';')[0].trim();
  const map: Record<string, string> = {
    'application/pdf': 'PDF',
    'application/msword': 'DOC',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'DOCX',
    'application/vnd.ms-excel': 'XLS',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'XLSX',
    'application/zip': 'ZIP',
    'application/x-zip-compressed': 'ZIP',
    'image/png': 'PNG',
    'image/jpeg': 'JPEG',
    'image/gif': 'GIF',
    'image/webp': 'WEBP',
    'text/plain': 'TXT',
    'application/octet-stream': 'FILE',
  };
  return map[mime] ?? mime.replace('application/', '').toUpperCase().slice(0, 8);
}

/** Icon category for a MIME type, used to pick a file glyph. */
export function fileIconKind(contentType: string | null | undefined): 'pdf' | 'sheet' | 'doc' | 'image' | 'archive' | 'file' {
  const mime = (contentType ?? '').toLowerCase().split(';')[0].trim();
  if (mime === 'application/pdf') return 'pdf';
  if (mime.includes('sheet') || mime.includes('excel')) return 'sheet';
  if (mime.includes('word') || mime.includes('document')) return 'doc';
  if (mime.startsWith('image/')) return 'image';
  if (mime.includes('zip') || mime.includes('compressed')) return 'archive';
  return 'file';
}

/** Truncated plain-text preview (already stripped of HTML by stripHtml). */
export function excerpt(text: string | null | undefined, maxLength = 200): string {
  if (!text) return '';
  const normalized = text.replace(/\s+/g, ' ').trim();
  if (normalized.length <= maxLength) return normalized;
  return `${normalized.slice(0, maxLength).trimEnd()}…`;
}

/** Initials for the company avatar: "Infosys" -> "IN", "GreyB Services" -> "GS". */
export function initials(name: string | null | undefined): string {
  const words = (name ?? '').trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return '?';
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return (words[0][0] + words[1][0]).toUpperCase();
}

/**
 * Sentence case for a server token that arrives in caps: "ALL SYSTEMS
 * OPERATIONAL" -> "All systems operational", "STOPPED" -> "Stopped".
 *
 * Every small status label routes through this so none of them ships as
 * tracked caps (Floor 67), while the raw uppercased token stays available
 * for tone/action lookups that key off it.
 */
export function sentenceCase(value: string): string {
  const text = value.trim().toLowerCase();
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : text;
}

/** How close a date is, in whole calendar days (negative = already past). */
export function daysUntil(value: string | null | undefined): number | null {
  if (!value) return null;
  const raw = value.includes('T') ? value : `${value}T00:00:00`;
  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return null;
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const that = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  return Math.round((that - today) / 86_400_000);
}

/**
 * Deadline wording + urgency for notices: a date that has passed or lands
 * inside a week is urgent (red); further out it stays quiet metadata.
 * Date-only strings are parsed as local dates so they never shift a day.
 * (Shared by the email notice card footer and its "Read more" detail.)
 */
export function deadlineInfo(value: string | null | undefined): { text: string; urgent: boolean } | null {
  if (!value) return null;
  const raw = value.includes('T') ? value : `${value}T00:00:00`;
  const days = daysUntil(value);
  if (days === null) return null;
  const label = formatDate(raw);
  if (days < 0) return { text: `Deadline passed ${label}`, urgent: true };
  if (days === 0) return { text: `Deadline today · ${label}`, urgent: true };
  if (days <= 7) return { text: `Deadline in ${days} day${days === 1 ? '' : 's'} · ${label}`, urgent: true };
  return { text: `Deadline ${label}`, urgent: false };
}
