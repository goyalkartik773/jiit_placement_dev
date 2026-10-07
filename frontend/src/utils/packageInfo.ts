/**
 * Role -> package figures advertised in a job's `packageinfo` HTML.
 *
 * WHY THIS EXISTS. `offers.ctc_total` is what a parsed offer mail said, and a
 * great many congratulation mails say nothing at all — they list "Role Offered"
 * and stop. Infosys is the clearest case: five offers, ONE of them carrying a
 * figure (DSE, ₹6.25 L), so L1 / L2 / L3 rendered as "Not disclosed" even
 * though the job posting spells every one of them out:
 *
 *   <li>Specialist Programmer L3 (Trainee): INR 21 LPA</li>
 *   <li>Specialist Programmer L2 (Trainee): INR 16 LPA,</li>
 *   <li>Specialist Programmer L1 (Trainee): INR 10 LPA + INR 1 Lakh Joining Bonus</li>
 *   <li>Digital Specialist Engineer (Trainee): INR 6.25 LPA + INR 75,000 Joining Bonus</li>
 *
 * `jobs.packageinfo` already travels with every company-wise row and with the
 * placed-students job, so this is a FRONTEND read of data the API already
 * ships — no new endpoint, no new column, nothing invented.
 *
 * It is a fallback, never an override: a figure the offer itself carried wins.
 * That is why DSE still reads ₹6.25 L (the mail said so) while L1 reads
 * ₹11 L (10 + 1 joining bonus) — the posting is the only source for it.
 */

export interface AdvertisedCtc {
  /** First money figure on the line, annual, in INR. */
  base: number;
  /** Any figure the line explicitly labels a joining bonus / sign-on, INR. */
  bonus: number;
  /** `base + bonus` — what the package actually totals. */
  total: number;
}

/**
 * A role label reduced to the key both sides of the rollup agree on.
 *
 * Mirrors the two moves of `fn_norm_role_v1` that change identity: the
 * contract phase is dropped ("Specialist Programmer - L1 (Trainee)" is the
 * same seat as "Specialist Programmer L1"), then every separator collapses.
 * The SQL reaches "specialist programmer l1" by re-dashing and re-spacing;
 * dropping non-alphanumerics lands on the same string without having to
 * re-implement its ordering rules.
 */
export function roleKey(label: string | null | undefined): string {
  return (label ?? '')
    .replace(/\u00a0/g, ' ')
    .replace(/\s*\(\s*trainee\s*\)/gi, ' ')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

/* -------------------------------------------------------------------------- */
/* Text extraction                                                             */
/* -------------------------------------------------------------------------- */

const ENTITIES: Record<string, string> = {
  '&nbsp;': ' ',
  '&amp;': '&',
  '&lt;': '<',
  '&gt;': '>',
  '&quot;': '"',
  '&#39;': "'",
  '&rsquo;': '’',
  '&lsquo;': '‘',
  '&mdash;': '—',
};

/** Tag soup -> the plain line a reader would see, with entities resolved. */
function stripTags(html: string): string {
  return html
    .replace(/<[^>]*>/g, ' ')
    .replace(/&#(\d+);/g, (_, code: string) => String.fromCodePoint(Number(code)))
    .replace(/&#x([0-9a-f]+);/gi, (_, code: string) => String.fromCodePoint(parseInt(code, 16)))
    .replace(/&[a-z]+;|&#\d+;/gi, (entity) => ENTITIES[entity.toLowerCase()] ?? ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * One "INR 21 LPA" / "Rs. 1,588,000" / "₹6.25 LPA" -> annual rupees.
 *
 * A figure without a unit is read as rupees when it is plausibly one (>= 1000)
 * and as Lakhs below that, because a bare "INR 10" on a compensation line has
 * never meant ten rupees. Anything that does not resolve returns null rather
 * than a guessed number.
 */
function toRupees(value: string, unit: string | undefined): number | null {
  const n = Number(value.replace(/,/g, ''));
  if (!Number.isFinite(n) || n <= 0) return null;

  const key = (unit ?? '').toLowerCase();
  if (key.startsWith('lpa') || key.startsWith('lakh') || key.startsWith('lac')) return Math.round(n * 100_000);
  if (key.startsWith('crore') || key === 'cr') return Math.round(n * 10_000_000);
  if (key === 'k') return Math.round(n * 1_000);
  return n >= 1000 ? Math.round(n) : Math.round(n * 100_000);
}

const MONEY = /(?:\b(?:inr|rs\.?|₹)\s*)([\d][\d,]*(?:\.\d+)?)\s*(crore|cr|lpa|lakhs?|lacs?|\bk\b|l)?/gi;

const BONUS_CONTEXT = /bonus|joining|sign[-\s]?on|one[-\s]?time|additional pay/i;

/** All money figures on one line, each with the words immediately around it. */
function moneyFigures(text: string): { value: number; context: string }[] {
  const out: { value: number; context: string }[] = [];
  MONEY.lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = MONEY.exec(text)) !== null) {
    const value = toRupees(match[1], match[2]);
    if (value === null) continue;
    // 60 chars before + 40 after is enough to see "… + INR 1 Lakh Joining Bonus"
    // without dragging the whole paragraph's vocabulary onto this figure.
    const from = Math.max(0, match.index - 60);
    const to = Math.min(text.length, match.index + match[0].length + 40);
    out.push({ value, context: text.slice(from, to) });
  }
  return out;
}

/**
 * The first annual figure a line of offer text states, in rupees.
 *
 * `ctcraw` is the text the extraction kept ("INR 21 LPA") and `ctctotal` is
 * its parsed number. When the parse missed, the raw line still carries the
 * figure — a summary that skipped it would quietly under-report the average,
 * so the same reader backs both: this returns exactly what `moneyFigures`
 * would list first, or null when the line names no figure at all.
 */
export function firstMoneyFigure(text: string | null | undefined): number | null {
  const figures = text ? moneyFigures(text) : [];
  return figures.length > 0 ? figures[0].value : null;
}

/* -------------------------------------------------------------------------- */
/* Public API                                                                  */
/* -------------------------------------------------------------------------- */

/**
 * `<li>Label: INR 21 LPA</li> …` -> `{ "specialist programmer l3": {…} }`.
 *
 * The first figure is the annual package; a later one only joins the total when
 * the sentence around it calls it a bonus. That keeps
 * "INR 10 LPA + INR 1 Lakh Joining Bonus" at ₹11 L while refusing to add a
 * second number from "Total CTC: INR 12 LPA (10 fixed + 2 variable)".
 *
 * Labels with no figure, or figures with no role-shaped label, are dropped:
 * they cannot be attributed to anyone, and printing them would be guessing.
 */
export function parsePackageInfo(html: string | null | undefined): Map<string, AdvertisedCtc> {
  const out = new Map<string, AdvertisedCtc>();
  if (!html) return out;

  const items = html.match(/<li[^>]*>[\s\S]*?<\/li>/gi) ?? [];
  for (const item of items) {
    const line = stripTags(item);
    const colon = line.indexOf(':');
    if (colon <= 0) continue;

    const label = roleKey(line.slice(0, colon));
    if (!label) continue;

    const figures = moneyFigures(line.slice(colon + 1));
    if (figures.length === 0) continue;

    const base = figures[0].value;
    let bonus = 0;
    for (let i = 1; i < figures.length; i += 1) {
      if (BONUS_CONTEXT.test(figures[i].context)) bonus += figures[i].value;
    }

    const existing = out.get(label);
    if (!existing || base + bonus > existing.total) {
      out.set(label, { base, bonus, total: base + bonus });
    }
  }

  return out;
}

export interface HasPackageInfo {
  packageinfo?: string | null;
}

/**
 * Every posting of one company folded into a single lookup table.
 *
 * Memoised on the array identity: `disclosedPackage` can be called several
 * times per row per render (the Dashboard draws three separate numbers from
 * one row), and re-running the HTML pass each time is pure waste. The cache
 * lives as long as the array does — a refetch produces a new array and
 * therefore a fresh table.
 */
const advertisedCache = new WeakMap<object, Map<string, AdvertisedCtc>>();

export function advertisementsFor(jobs: HasPackageInfo[] | null | undefined): Map<string, AdvertisedCtc> {
  if (!jobs) return new Map();
  const cached = advertisedCache.get(jobs);
  if (cached) return cached;

  const out = new Map<string, AdvertisedCtc>();
  for (const job of jobs) {
    for (const [key, entry] of parsePackageInfo(job.packageinfo)) {
      const existing = out.get(key);
      if (!existing || entry.total > existing.total) out.set(key, entry);
    }
  }

  advertisedCache.set(jobs, out);
  return out;
}

/**
 * The package the posting advertises for `role`, or null.
 *
 * EXACT key only. A containment fallback would answer "Specialist Programmer /
 * Digital Specialist Engineer" with the DSE figure — a number for one of two
 * seats the label names — and an em dash beats a plausible wrong one. Both
 * sides of the lookup are folded by `roleKey`, which reproduces the two cases
 * the server's own `fn_norm_role_v1` has to reconcile.
 */
export function lookupAdvertised(
  map: Map<string, AdvertisedCtc> | null | undefined,
  role: string | null | undefined,
): AdvertisedCtc | null {
  const key = roleKey(role);
  if (!key || !map || map.size === 0) return null;
  return map.get(key) ?? null;
}

/** Annual INR the posting advertises for a role, or null when it names none. */
export function advertisedCtc(
  map: Map<string, AdvertisedCtc> | null | undefined,
  role: string | null | undefined,
): number | null {
  const entry = lookupAdvertised(map, role);
  return entry && entry.total > 0 ? entry.total : null;
}

/**
 * Cache for `advertisedCtcFromPosting`.
 *
 * A list screen renders one cell per (student × company) and re-renders on
 * every keystroke of the search box, so the same `packageinfo` string — the
 * whole Infosys compensation block, a few hundred characters — would be
 * re-parsed on each of them. The key is the string itself, so identical
 * postings share one table; the cap keeps a long session from holding an
 * unbounded number of them.
 */
const postingCache = new Map<string, Map<string, AdvertisedCtc>>();
const POSTING_CACHE_MAX = 50;

/**
 * What the POSTING advertises for one offer, in annual INR, or null.
 *
 * The fallback chain, least specific first:
 *   1. `packageinfo`, matched on the offer's exact role — this is the only
 *      source that knows Specialist Programmer L1 is 10 + 1 Lakh and L3 is
 *      21 LPA;
 *   2. `advertised` (`jobs.package`), the posting's single headline figure;
 *   3. null, which the caller renders as "Not disclosed".
 *
 * Step 1 is skipped entirely when `packageinfo` is null — the server only
 * sends it for offers that disclosed nothing, so an offer carrying its own
 * figure never pays for a parse it will not use.
 */
export function advertisedCtcFromPosting(
  packageinfo: string | null | undefined,
  role: string | null | undefined,
  advertised?: number | null,
): number | null {
  if (packageinfo) {
    let parsed = postingCache.get(packageinfo);
    if (!parsed) {
      parsed = parsePackageInfo(packageinfo);
      if (postingCache.size >= POSTING_CACHE_MAX) postingCache.clear();
      postingCache.set(packageinfo, parsed);
    }
    const byRole = advertisedCtc(parsed, role);
    if (byRole !== null) return byRole;
  }
  return advertised && advertised > 0 ? advertised : null;
}
