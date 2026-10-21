import { useCallback, useEffect, useState } from 'react';
import { ApiError } from '../services/apiClient';
import {
  fetchBranchStats,
  fetchCompanyPlacements,
  fetchSeasonOverview,
  fetchStudentSearch,
} from '../services/placementService';
import { useSeason } from '../season/SeasonProvider';
import { LIVE_SEASON } from '../season/seasonConstants';
import type { CompanyRow, StudentOffer, StudentSearchRow } from '../types/dashboard.types';
import { advertisementsFor, advertisedCtcFromPosting, firstMoneyFigure, roleKey } from '../utils/packageInfo';
import { branchFromRoll } from '../utils/branchFromRoll';

/**
 * Aggregates for the client Dashboard, folded from TWO read-only endpoints
 * the client already uses — GET /api/placements/company-wise (Company-Wise
 * screen) and GET /api/placements/students (Student Search) — both of which
 * the backend caps at 100 rows a page, so every page is fetched and summed
 * client-side. No number is invented: each one is a sum, a count or an
 * extreme over rows that the API actually returned.
 *
 * WHY BOTH FEEDS. The company feed is the only source that knows which
 * companies placed somebody, but summing its `placedstudents` column counts
 * OFFERS, not PEOPLE: a student holding two offers is inside that sum twice.
 * The student feed is one row per student, so "how many students are placed"
 * can only be answered there. The Dashboard therefore takes its people
 * numbers (head-count, branches, bands, average, highest) from students and
 * its company numbers (who placed, who is on top, who is recent) from the
 * company feed, and prints both figures where the two could be confused.
 */

const PAGE_SIZE = 100; // backend maximum (PlacementController clamps to 100)
const MAX_PAGES = 10; // 1000 companies — far beyond the corpus, a safety net

export interface PackageBand {
  label: string;
  /** Distinct placed students whose best offer lands inside the band. */
  students: number;
  /** Companies those students hold their best offer from. */
  companies: number;
}

export interface BranchTotal {
  /** Branch label exactly as the roll rule spells it ("CSE", "Intg. MTech"). */
  branch: string;
  /** Distinct placed students in that branch. */
  students: number;
}

export interface PlacementSummary {
  /** TotalCount reported by the API — companies with at least one job. */
  companiesTotal: number;
  /** Rows actually read (<= companiesTotal when MAX_PAGES is hit). */
  companiesRead: number;
  /**
   * DISTINCT students with at least one placed offer — read from the student
   * feed, where one row is one person, so a student holding offers from three
   * companies is counted once. The company feed's `placedstudents` sum (the
   * offer count) travels beside it as `offersPlaced`; the two are different
   * facts and the page never uses one label for both.
   */
  studentsPlaced: number;
  /** Placed offers behind `studentsPlaced` — this is what may exceed it. */
  offersPlaced: number;
  /** Rows with placedstudents > 0. */
  companiesPlacing: number;
  /**
   * The best figure any placed offer actually states, and the company that
   * offer belongs to — the record banner. Sourced from the same offers the
   * "Highest package" tile reads, so the two can never disagree.
   */
  record: { company: string; figure: number; students: number } | null;
  /** Largest figure across placed offers, in annual INR. */
  highestPackage: number | null;
  /** Each placed student's best figure, averaged across those who have one. */
  averagePackage: number;
  /** Placed students whose offers state no figure at all (excluded, not 0). */
  undisclosedStudents: number;
  /**
   * Distinct branch labels with at least one placed student — the union of
   * every row's `branches[]`, never a sum (a branch appearing at three
   * companies counts once).
   */
  streamsCovered: number;
  /** Distinct campus labels with at least one placed student (same union rule). */
  campusesCovered: number;
  /**
   * Placed students per package band — one student, one band, assigned from
   * their own best offer. `students` therefore adds back up to the number of
   * students that carry a figure, never to the offer count.
   */
  bands: PackageBand[];
  /**
   * Placed students per branch, highest first — one student counted once,
   * labelled by the same roll rule the Company-Wise feed uses. Together with
   * `studentsPlaced` this is the donut's whole contract: the page folds the
   * tail into "Other" and adds a "Branch not stated" slice when a row arrived
   * without a breakdown, so the slices always add back up to `studentsPlaced`.
   */
  branchTotals: BranchTotal[];
  /**
   * Every company that placed someone AND discloses a package, ordered by
   * that package — highest first. This is the ranking behind the Dashboard's
   * "Top 5 companies" and Analytics' "Top companies", and it deliberately
   * ignores headcount: a firm hiring fifty students at a modest package must
   * not out-rank one paying double for two.
   *
   * Uncapped on purpose. The two screens take 5 and 10 rows, so a shared
   * `slice(0, 6)` would starve the wider one — callers cut what they show.
   */
  topOffers: CompanyRow[];
  /** Companies with the most recent `lastplacedat`. */
  recentCompanies: CompanyRow[];
}

/**
 * The highest package the feed discloses for a company: the best role CTC
 * (from offer students), the best job package, or the top figure printed in a
 * posting's own compensation structure, whichever is larger. All three come
 * back as annual INR; 0 / null means "not disclosed" and is never treated as a
 * real figure.
 *
 * The third source exists because a company can advertise a ladder of packages
 * while `jobs.package` carries only one of them — Infosys posts 7,00,000 but
 * its structure lists 10 / 16 / 21 LPA for L1 / L2 / L3, none of which any
 * congratulation mail priced. It is admitted ONLY for a line naming one of the
 * roles this company actually lists, so a "Stipend during internship" bullet
 * can never be mistaken for a package.
 */
export function disclosedPackage(row: CompanyRow): number {
  let best = 0;
  for (const role of row.roles ?? []) {
    if (typeof role.ctcmax === 'number' && role.ctcmax > best) best = role.ctcmax;
  }
  for (const job of row.jobs ?? []) {
    if (typeof job.package === 'number' && job.package > best) best = job.package;
  }

  const listed = row.roles ?? [];
  if (listed.length > 0) {
    const known = new Set(listed.map((role) => roleKey(role.role)));
    for (const [key, entry] of advertisementsFor(row.jobs)) {
      if (entry.total > best && known.has(key)) best = entry.total;
    }
  }

  return best;
}

const BANDS: { label: string; min: number; max: number }[] = [
  { label: 'Under ₹5L', min: 0, max: 500_000 },
  { label: '₹5L – ₹10L', min: 500_000, max: 1_000_000 },
  { label: '₹10L – ₹20L', min: 1_000_000, max: 2_000_000 },
  { label: '₹20L and above', min: 2_000_000, max: Infinity },
];

function bandLabel(pkg: number): string {
  return BANDS.find((band) => pkg >= band.min && pkg < band.max)?.label ?? BANDS[BANDS.length - 1].label;
}

/**
 * What ONE placed offer states, in annual INR. 0 means "nothing states a
 * figure" — never a zero to average in.
 *
 * The offer's own parsed number wins, then the raw text the extraction kept
 * (the parse can miss a figure the mail plainly printed), then the posting's
 * role-matched advertisement. The chain is the same order the Student Search
 * screen shows a pill in, so a number this summary averages over is the
 * number that screen would print for the same offer.
 */
function offerFigure(offer: StudentOffer): number {
  if (typeof offer.ctctotal === 'number' && offer.ctctotal > 0) return offer.ctctotal;
  const fromText = firstMoneyFigure(offer.ctcraw);
  if (fromText && fromText > 0) return fromText;
  const advertised = advertisedCtcFromPosting(offer.packageinfo, offer.role, offer.advertised);
  return advertised && advertised > 0 ? advertised : 0;
}

/**
 * Fold both feeds into the four hero numbers, the band chart and the strips.
 *
 * The split of responsibility is deliberate and is the whole point of the
 * second argument:
 *
 *   company feed -> companiesTotal / companiesRead / companiesPlacing /
 *                   streamsCovered / campusesCovered / topOffers /
 *                   recentCompanies   (facts about companies)
 *   student feed -> studentsPlaced / offersPlaced / bands / branchTotals /
 *                   averagePackage / highestPackage / undisclosedStudents /
 *                   record             (facts about people and money)
 *
 * Mixing the two is how "431 students" got printed for 387 people.
 */
export function summarize(
  companyRows: CompanyRow[],
  companiesTotal: number,
  studentRows: StudentSearchRow[],
): PlacementSummary {
  // Pages are read sequentially, but TotalCount can move between them, so a
  // company may legitimately appear twice. Count each one exactly once.
  const byCompany = new Map<string, CompanyRow>();
  for (const row of companyRows) {
    if (!row || typeof row.company !== 'string') continue;
    if (!byCompany.has(row.company)) byCompany.set(row.company, row);
  }
  const unique = [...byCompany.values()];

  let companiesPlacing = 0;
  // Coverage is a SET union, not a sum: the same branch/campus at three
  // companies is one stream/campus, and a label of "" must never become one.
  const streams = new Set<string>();
  const campuses = new Set<string>();

  for (const row of unique) {
    if ((Number(row.placedstudents) || 0) <= 0) continue;
    companiesPlacing += 1;
    for (const item of row.branches ?? []) {
      const label = (item?.branch ?? '').trim();
      if (label) streams.add(label);
    }
    for (const item of row.campuses ?? []) {
      const label = (item?.campus ?? '').trim();
      if (label) campuses.add(label);
    }
  }

  // Ranked by the package itself, never by headcount: a company that placed
  // many students at a low package must not read as a "top offer".
  const byPackage = unique
    .filter((row) => (Number(row.placedstudents) || 0) > 0 && disclosedPackage(row) > 0)
    .sort((a, b) => disclosedPackage(b) - disclosedPackage(a));
  const byRecent = [...unique]
    .filter((row) => row.lastplacedat && row.placedstudents > 0)
    // `lastplacedat` is the arrival of the newest congratulation mail, so a
    // batch of companies confirmed by the SAME message legitimately ties. Sort
    // the tie deterministically (headcount, then name) instead of leaving the
    // order to whatever order the paged feed happened to return.
    .sort(
      (a, b) =>
        Date.parse(b.lastplacedat!) - Date.parse(a.lastplacedat!) ||
        (Number(b.placedstudents) || 0) - (Number(a.placedstudents) || 0) ||
        a.company.localeCompare(b.company),
    );

  // ---- students: one row per person --------------------------------------
  // The student feed is keyed on the student's rollkey, so a duplicate can
  // only come from a TotalCount that moved between pages — folded here for
  // the same reason the company rows are.
  const byStudent = new Map<string, StudentSearchRow>();
  for (const row of studentRows) {
    if (!row) continue;
    const id =
      (row.rollno ?? '').trim() ||
      (row.email ?? '').trim() ||
      (row.studentname ?? '').trim() ||
      `#${byStudent.size}`;
    if (!byStudent.has(id)) byStudent.set(id, row);
  }

  let studentsPlaced = 0;
  let offersPlaced = 0;
  let figureTotal = 0;
  let figureStudents = 0;
  let undisclosedStudents = 0;
  let highestFigure = 0;
  let recordCompany: string | null = null;

  const bandMap = new Map<string, PackageBand>();
  for (const band of BANDS) bandMap.set(band.label, { label: band.label, students: 0, companies: 0 });
  /** Distinct companies feeding each band, so `companies` is never a sum. */
  const bandCompanies = new Map<string, Set<string>>();
  // Head-count per branch — the donut's feed, from the same roll rule the
  // Company-Wise screen uses, so the two screens name branches identically.
  const branchMap = new Map<string, number>();
  /** Distinct students placed per company — the record banner's head-count. */
  const studentsAtCompany = new Map<string, Set<string>>();

  for (const [identity, row] of byStudent) {
    const placedOffers = (row.offers ?? []).filter((offer) => offer && offer.source === 'placed');
    if (placedOffers.length === 0) continue;
    studentsPlaced += 1;

    let best = 0;
    let bestCompany: string | null = null;

    for (const offer of placedOffers) {
      offersPlaced += 1;
      const company = (offer.company ?? '').trim();
      if (company) {
        let placed = studentsAtCompany.get(company);
        if (!placed) {
          placed = new Set();
          studentsAtCompany.set(company, placed);
        }
        placed.add(identity);
      }

      const figure = offerFigure(offer);
      if (figure > best) {
        best = figure;
        bestCompany = company || null;
      }
      if (figure > highestFigure) {
        highestFigure = figure;
        recordCompany = company || null;
      }
    }

    const branch = branchFromRoll(row.rollno);
    branchMap.set(branch, (branchMap.get(branch) ?? 0) + 1);

    if (best > 0) {
      figureTotal += best;
      figureStudents += 1;
      const label = bandLabel(best);
      const band = bandMap.get(label);
      if (band) band.students += 1;
      if (bestCompany) {
        let owners = bandCompanies.get(label);
        if (!owners) {
          owners = new Set();
          bandCompanies.set(label, owners);
        }
        owners.add(bestCompany);
      }
    } else {
      // Excluded from the average and from every band — a student with no
      // figure is not a student worth ₹0.
      undisclosedStudents += 1;
    }
  }

  for (const [label, owners] of bandCompanies) {
    const band = bandMap.get(label);
    if (band) band.companies = owners.size;
  }

  const record =
    highestFigure > 0 && recordCompany
      ? {
          company: recordCompany,
          figure: highestFigure,
          students: studentsAtCompany.get(recordCompany)?.size ?? 0,
        }
      : null;

  return {
    companiesTotal,
    companiesRead: unique.length,
    studentsPlaced,
    offersPlaced,
    companiesPlacing,
    record,
    highestPackage: highestFigure > 0 ? highestFigure : null,
    averagePackage: figureStudents > 0 ? Math.round(figureTotal / figureStudents) : 0,
    undisclosedStudents,
    streamsCovered: streams.size,
    campusesCovered: campuses.size,
    bands: BANDS.map((band) => bandMap.get(band.label)!),
    branchTotals: [...branchMap.entries()]
      .map(([branch, students]) => ({ branch, students }))
      .sort((a, b) => b.students - a.students || a.branch.localeCompare(b.branch)),
    topOffers: byPackage,
    recentCompanies: byRecent.slice(0, 6),
  };
}

export interface UsePlacementSummaryState {
  summary: PlacementSummary | null;
  /** True only for the first load (drives skeletons). */
  loading: boolean;
  error: ApiError | Error | null;
}

// --------------------------------------------------------------------------- #
// The shared read
// --------------------------------------------------------------------------- #

/**
 * How long a computed summary is served without going back to the API.
 *
 * The two placement feeds together are by a distance the most expensive read
 * the client makes, and the Dashboard and Analytics both ask for exactly the
 * same rows. Sixty seconds is long enough that moving between routes never
 * re-pays it, and short enough that a placement officer re-syncing the source
 * sees their work inside a minute. `reload()` ignores this window.
 */
const CACHE_TTL_MS = 60_000;

/** Cached summaries keyed by season — live and archived are DIFFERENT data. */
const summaryCache = new Map<string, { value: PlacementSummary; at: number }>();
/** In-flight loads keyed by season, shared by every caller waiting on the same rows. */
const inflight = new Map<string, Promise<PlacementSummary>>();

function freshSummary(season: string): PlacementSummary | null {
  const entry = summaryCache.get(season);
  if (!entry) return null;
  if (Date.now() - entry.at >= CACHE_TTL_MS) {
    summaryCache.delete(season);
    return null;
  }
  return entry.value;
}

/**
 * Read every page of BOTH feeds.
 *
 * Page 1 of each has to land first — it is the only thing that says how many
 * pages exist — and that used to gate a strictly serial `for` loop, so a
 * five-page feed cost five round trips one after the other. Every page after
 * the first is independent, so they now fan out together: each feed costs two
 * round trips regardless of corpus size, and the two feeds run alongside each
 * other, so the whole read is still two round trips.
 *
 * Deliberately takes no `AbortSignal`. The result is cached and shared, so
 * the first component to unmount must not be able to cancel a fetch that the
 * next one is still waiting on; the work finishes and warms the cache.
 */
async function readAllPages<T>(
  read: (page: number) => Promise<{ items: T[]; totalCount: number }>,
): Promise<{ items: T[]; totalCount: number }> {
  const first = await read(1);
  const pages = Math.max(1, Math.min(Math.ceil(first.totalCount / PAGE_SIZE), MAX_PAGES));
  if (pages === 1) return first;

  const rest = await Promise.all(
    Array.from({ length: pages - 1 }, (_unused, index) => read(index + 2)),
  );

  // TotalCount can move between pages, so a row may legitimately appear
  // twice — `summarize` folds duplicates down to one row per key.
  return {
    items: first.items.concat(...rest.map((page) => page.items)),
    totalCount: first.totalCount,
  };
}

async function readSummaryPages(): Promise<PlacementSummary> {
  const [companies, students] = await Promise.all([
    readAllPages((page) => fetchCompanyPlacements({ page, pageSize: PAGE_SIZE })),
    readAllPages((page) => fetchStudentSearch({ page, pageSize: PAGE_SIZE })),
  ]);

  return summarize(companies.items, companies.totalCount, students.items);
}

/**
 * The ARCHIVED season's summary.
 *
 * The live summary folds two feeds into headline numbers. The archive cannot do
 * that honestly: its detailed student list names MORE students (1062) than the
 * authoritative season headline (734 placed / 946 offers), and the mandate is
 * that the headline is the truth and the two are never reconciled. So the
 * headline numbers (placed / offers / companies / money) come from the
 * OVERVIEW endpoint, the branch split comes from the snapshot's own per-branch
 * aggregates (which sum exactly to 734), and only the company strips (top
 * offers) come from the detail feed — offer-level facts, the same kind the live
 * company strip already shows.
 *
 * `bands` is left empty: a package-band breakdown cannot be drawn at the 734
 * population without inventing data, so the Dashboard hides that panel for the
 * archive rather than print a chart that contradicts its own headline.
 */
async function readHistoricalSummary(season: string): Promise<PlacementSummary> {
  const [overview, branchStats, companyFeed] = await Promise.all([
    fetchSeasonOverview(season),
    fetchBranchStats(season),
    readAllPages((page) => fetchCompanyPlacements({ page, pageSize: PAGE_SIZE, season })),
  ]);

  const headline = overview.headline;
  // Headline packages are stated in LPA; every figure this hook returns is
  // annual INR, exactly like the live path.
  const toInr = (lpa: number | null): number | null => (typeof lpa === 'number' ? Math.round(lpa * 100_000) : null);

  // Company-derived fields, identical in spirit to `summarize`'s company half.
  const byCompany = new Map<string, CompanyRow>();
  for (const row of companyFeed.items) {
    if (!row || typeof row.company !== 'string') continue;
    if (!byCompany.has(row.company)) byCompany.set(row.company, row);
  }
  const unique = [...byCompany.values()];

  const topOffers = unique
    .filter((row) => (Number(row.placedstudents) || 0) > 0 && disclosedPackage(row) > 0)
    .sort((a, b) => disclosedPackage(b) - disclosedPackage(a));
  const top = topOffers[0] ?? null;
  const record = top
    ? { company: top.company, figure: disclosedPackage(top), students: Number(top.placedstudents) || 0 }
    : null;

  // The branch split, from the snapshot's own per-branch placed counts (sum 734).
  const branchTotals: BranchTotal[] = (branchStats.branches ?? [])
    .map((branch) => ({ branch: branch.branch, students: Number(branch.placedstudents) || 0 }))
    .sort((a, b) => b.students - a.students || a.branch.localeCompare(b.branch));

  return {
    companiesTotal: headline?.companiesTotal ?? companyFeed.totalCount,
    companiesRead: unique.length,
    studentsPlaced: headline?.placed ?? 0,
    offersPlaced: headline?.totalOffers ?? 0,
    companiesPlacing: headline?.companiesWithData ?? 0,
    record,
    highestPackage: toInr(headline?.highestPackage ?? null),
    averagePackage: toInr(headline?.avgPackage ?? null) ?? 0,
    undisclosedStudents: 0,
    streamsCovered: branchStats.branches?.length ?? 0,
    // No per-student campus in the snapshot — honest zero, never invented.
    campusesCovered: 0,
    bands: [],
    branchTotals,
    topOffers,
    // The snapshot has no placement dates, so there is nothing to order "recent" by.
    recentCompanies: [],
  };
}

function loadSummary(season: string): Promise<PlacementSummary> {
  const hit = freshSummary(season);
  if (hit) return Promise.resolve(hit);

  let pending = inflight.get(season);
  if (!pending) {
    const read = season === LIVE_SEASON ? readSummaryPages() : readHistoricalSummary(season);
    pending = read
      .then((summary) => {
        summaryCache.set(season, { value: summary, at: Date.now() });
        return summary;
      })
      .finally(() => {
        inflight.delete(season);
      });
    inflight.set(season, pending);
  }
  return pending;
}

export function usePlacementSummary(): UsePlacementSummaryState & { reload: () => void } {
  const { season } = useSeason();

  // Seed from the warm cache for THIS season so a return visit renders on its
  // very first paint instead of flashing a skeleton and correcting itself.
  const [state, setState] = useState<UsePlacementSummaryState>(() => {
    const hit = freshSummary(season);
    return { summary: hit, loading: hit === null, error: null };
  });
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    let live = true;
    // Reset to THIS season's cache (null on a first visit) — never carry the
    // previous season's figures on screen while the new ones load.
    const hit = freshSummary(season);
    setState({ summary: hit, loading: hit === null, error: null });

    loadSummary(season).then(
      (summary) => {
        if (live) setState({ summary, loading: false, error: null });
      },
      (error: unknown) => {
        if (live) setState((prev) => ({ summary: prev.summary, loading: false, error: error as Error }));
      },
    );

    // A cache-backed read is shared, so nothing here can be cancelled — only
    // whether this particular subscriber still wants the answer.
    return () => {
      live = false;
    };
  }, [season, retryToken]);

  const reload = useCallback(() => {
    summaryCache.delete(season);
    setRetryToken((token) => token + 1);
  }, [season]);

  return { ...state, reload };
}
