import { Link } from 'react-router-dom';
import { EmptyState } from '../../components/common/EmptyState/EmptyState';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
import { Icon } from '../../components/common/Icon/Icon';
import { ListSkeleton } from '../../components/common/ListSkeleton/ListSkeleton';
import { Avatar } from '../../components/ui/Avatar/Avatar';
import { CalloutBanner } from '../../components/ui/CalloutBanner/CalloutBanner';
import { Card } from '../../components/ui/Card/Card';
import { DonutChart } from '../../components/ui/DonutChart/DonutChart';
import { PageHeader } from '../../components/ui/PageHeader/PageHeader';
import { HeroStat } from '../../components/ui/HeroStat/HeroStat';
import { Pill } from '../../components/ui/Pill/Pill';
import { StatCard } from '../../components/ui/StatCard/StatCard';
import { disclosedPackage, usePlacementSummary } from '../../hooks/usePlacementSummary';
import type { BranchTotal } from '../../hooks/usePlacementSummary';
import { ArchivedNote } from '../../season/SeasonLabels';
import { useSeason, LIVE_SEASON } from '../../season/SeasonProvider';
import { formatDate, formatLpa, lpaFigure } from '../../utils/format';
import type { CompanyRow } from '../../types/dashboard.types';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './Dashboard.scss';

/** Tint of a bar fill — one per package band, so the bands stay tellable apart. */
type BarTone = 'teal' | 'accent' | 'indigo' | 'green';

/** One horizontal bar: label · track · value. */
function BarRow({
  label,
  value,
  pct,
  tone = 'accent',
}: {
  label: string;
  value: string;
  pct: number;
  tone?: BarTone;
}) {
  return (
    <li className="dash-bars__row">
      <span className="dash-bars__label">{label}</span>
      <span className="dash-bars__track" aria-hidden="true">
        <span className={`dash-bars__fill dash-bars__fill--${tone}`} style={{ width: `${Math.max(pct, 2)}%` }} />
      </span>
      <span className="dash-bars__value">{value}</span>
    </li>
  );
}

/** Company row of the highlight strips: avatar · name · the number. */
function CompanyLine({ row, meta, tone }: { row: CompanyRow; meta: string; tone: 'accent' | 'green' }) {
  return (
    <li className="dash-highlight__item">
      <Avatar name={row.company} size={38} radius={10} />
      <span className="dash-highlight__identity">
        <span className="dash-highlight__name" title={row.company}>
          {row.company}
        </span>
        <span className="dash-highlight__meta">{meta}</span>
      </span>
      <span className={`dash-highlight__figure dash-highlight__figure--${tone}`}>
        {tone === 'green' ? (formatLpa(disclosedPackage(row)) ?? '—') : row.placedstudents.toLocaleString()}
      </span>
    </li>
  );
}

/**
 * How many branches the donut names before folding the tail into "Other".
 * Four keeps the legend to one short column (five rows beside a 148px ring)
 * while still naming every stream that carries a real share — the fifth-largest
 * branch on this feed is 4.3% of the total, so anything past four is noise a
 * reader has to decode instead of a fact they can use.
 */
const NAMED_BRANCHES = 4;

/**
 * Turn the hook's per-branch totals into donut slices that add back up to
 * `studentsPlaced` — the ONE invariant this panel must not break:
 *
 *   1. the top N branches, exactly as the feed spells them;
 *   2. everything below the cut, folded into "Other";
 *   3. any placed student whose row arrived with NO branch breakdown, in its
 *      own "Branch not stated" slice — never silently dropped, because a
 *      donut that quietly loses heads under-reports the total it sits under.
 *
 * On the live feed step 3 is empty (every placing row ships a breakdown that
 * sums to its own headcount), but the branch field is optional, so the rule
 * is implemented rather than assumed.
 */
function donutSegments(branchTotals: BranchTotal[], studentsPlaced: number) {
  const named = branchTotals.slice(0, NAMED_BRANCHES);
  const folded = branchTotals.slice(NAMED_BRANCHES).reduce((sum, entry) => sum + entry.students, 0);
  const stated = branchTotals.reduce((sum, entry) => sum + entry.students, 0);
  const unstated = Math.max(0, studentsPlaced - stated);

  const slices: { label: string; value: number; color?: string }[] = [
    ...named.map((entry) => ({ label: entry.branch, value: entry.students })),
    // Colours beyond the default palette are explicit so the tail cannot pick
    // up an accent hue and read as a branch of its own.
    ...(folded > 0 ? [{ label: 'Other', value: folded, color: 'var(--ui-muted)' }] : []),
    ...(unstated > 0
      ? [{ label: 'Branch not stated', value: unstated, color: 'var(--ui-tint-neutral-ink)' }]
      : []),
  ];

  // The roll rule has a branch of its own called "Other" — a roll no range
  // matches — so a named slice and the folded tail can legitimately share a
  // label. One legend row per label, their heads added: a donut printing the
  // same name twice reads as two branches, and the shares would not add up.
  const merged = new Map<string, { label: string; value: number; color?: string }>();
  for (const slice of slices) {
    const seen = merged.get(slice.label);
    if (seen) seen.value += slice.value;
    else merged.set(slice.label, { ...slice });
  }
  return [...merged.values()];
}

/**
 * Client home.
 *
 * A calm, celebratory summary rather than an analytical dashboard: an anchor
 * pair, four tiles, one record banner, a breakdown row, the package bands on
 * their own row, and a highlight strip. Every figure is summed from the two
 * read-only feeds the Company-Wise and Student Search screens use — people
 * from the student feed, companies from the company feed — and nothing here
 * is estimated, extrapolated or hand-entered.
 */
export function Dashboard() {
  useDocumentTitle('Dashboard');
  const { summary, loading, error, reload } = usePlacementSummary();
  const { isHistorical, label: seasonLabel, setSeason } = useSeason();

  if (error && !summary) {
    return (
      <div className="page dashboard">
        <ErrorState title="Could not load the dashboard" message={error.message} onRetry={reload} />
      </div>
    );
  }

  if (loading || !summary) {
    return (
      <div className="page dashboard">
        <ListSkeleton count={4} label="Loading placements" />
      </div>
    );
  }

  if (summary.studentsPlaced === 0) {
    return (
      <div className="page dashboard">
        {/* Same `PageHeader` as the populated view — the empty state used to
            hand-roll a second header block whose CSS no longer exists. No
            eyebrow: the populated view's hero carries the session label, and
            the two views must not disagree about what sits above the title. */}
        <PageHeader title="Placement Dashboard" />
        <EmptyState
          title="No placements recorded yet"
          description="The dashboard lights up as soon as the first offer is matched to a student."
        />
      </div>
    );
  }

  const maxBand = Math.max(1, ...summary.bands.map((band) => band.students));
  // Ranked list shows five, so the bars are scaled to the five a reader can
  // actually see — a sixth company outside the panel would only flatten them.
  //
  // RANKED BY PACKAGE, NOT HEADCOUNT. `topOffers` already carries that order,
  // so the bar scale and the printed figure have to be packages too: a list
  // sorted by money but measured in heads would render bars that descend for
  // no visible reason.
  const topFive = summary.topOffers.slice(0, 5);
  const maxCompany = Math.max(1, ...topFive.map((row) => disclosedPackage(row)));
  const highestLpa = lpaFigure(summary.highestPackage);
  const averageLpa = lpaFigure(summary.averagePackage);

  // The record behind the banner: the same OFFER `highestPackage` read, so
  // the company name, the head-count and the figure cannot disagree — they
  // are three fields of one number rather than two feeds' worth of guesses.
  const record = summary.record;
  const recordLpa = record ? lpaFigure(record.figure) : null;
  const recordPlaced = record?.students ?? 0;

  return (
    <div className="page dashboard">
      {/* Named, not sized: the header says which screen this is and stops
          there. The banner underneath is the focal point of this page, and
          letting the title stay plain is what allows it to be one. The
          session label lives in the banner, so it is stated once. */}
      <PageHeader title="Placement Dashboard" />

      {/* The archive says so in words before a single figure is read — a
          frozen snapshot must never pass for the live feed. */}
      {isHistorical ? <ArchivedNote onSwitchToLive={() => setSeason(LIVE_SEASON)} /> : null}

      {/* ---------------------------------------------------------------- */}
      {/* THE FOCAL POINT. The product identity, promoted from a muted line  */}
      {/* under the title to a hero in its own right — it used to compete     */}
      {/* with a summary card and a tinted tile row for attention, and lost.  */}
      {/*                                                                    */}
      {/* Nothing here is derived. The headline is the tagline, the sub is a  */}
      {/* sentence, and the only figures on this block live in the strip      */}
      {/* below it. The six dark-palette colours are listed with their        */}
      {/* measured contrast in Dashboard.scss; they are deliberately not      */}
      {/* added to the `--ui-*` light-surface token set.                      */}
      {/* ---------------------------------------------------------------- */}
      <section className="dash-banner" aria-labelledby="dash-banner-title">
        <div className="dash-banner__body">
          <p className="dash-banner__eyebrow">Placement Cell · Session {seasonLabel}</p>
          {/* A hairline that a soft highlight travels along on a slow loop.
              It states nothing and claims no timestamp — it exists purely so
              the block reads as a surface something is arriving on, rather
              than as a poster that was printed once. */}
          <span className="dash-banner__feed" aria-hidden="true" />
          <h2 className="dash-banner__title" id="dash-banner-title">
            JIIT Placements
            <br />
            <span className="dash-banner__accent">Unfiltered.</span>
          </h2>
          <p className="dash-banner__sub">The numbers. The companies. The placement picture — in one place.</p>
        </div>

        {/* `usePlacementSummary` returns no timestamp, so there is no
            "last updated" this component could print honestly — and a
            fabricated one would be the one thing on this page that lies.
            The indicator instead says what is true and shows it: the dot
            pings, the rail sweeps, and the source is named. On the archive
            it says the opposite of "live": a frozen snapshot that is NOT
            pulling anything. */}
        <p className={isHistorical ? 'dash-banner__live is-archived' : 'dash-banner__live'}>
          <span className="dash-banner__live-dot" aria-hidden="true" />
          <span className="dash-banner__live-text">
            {isHistorical ? (
              <>
                <span className="dash-banner__live-label">Archived snapshot</span>
                <span className="dash-banner__live-sub">Final {seasonLabel} figures</span>
              </>
            ) : (
              <>
                <span className="dash-banner__live-label">Live feed</span>
                <span className="dash-banner__live-sub">Pulling new placements</span>
              </>
            )}
          </span>
        </p>
      </section>

      {/* ---------------------------------------------------------------- */}
      {/* The standing sentence, demoted from the page header to a strip      */}
      {/* beneath the banner. Same two figures, same feed, same wording — it  */}
      {/* now supports the hero instead of rivaling it, which is the         */}
      {/* whole point of moving it down here.                                */}
      {/* ---------------------------------------------------------------- */}
      <div className="dash-announce">
        <Icon name="info" size={17} className="dash-announce__icon" />
        {/* One flowing sentence, not four flex children: JSX strips the
            newline between elements, so the spans used to run together as
            "420students ... from46companies" in the accessibility tree. The
            spaces are explicit here; the flex gap only handles the icon. */}
        <p className="dash-announce__text">
          <strong>{summary.studentsPlaced.toLocaleString()}</strong>
          {' '}students have accepted{' '}
          <strong>{summary.offersPlaced.toLocaleString()}</strong>
          {' '}offers from{' '}
          <strong>{summary.companiesPlacing.toLocaleString()}</strong>
          {' '}companies so far.
        </p>
      </div>

      {/* ---------------------------------------------------------------- */}
      {/* THE ANCHOR, split into two cards. The headline figure and the one  */}
      {/* true X / Y on this feed used to share one surface behind a         */}
      {/* hairline; standing them side by side gives each its own frame, so  */}
      {/* the eye lands on 420 first and on 46 / 92 as the qualifier it is. */}
      {/* Same StatCard vocabulary, same figures — 420, 46 and 92 are exactly */}
      {/* what the old block printed.                                        */}
      {/* ---------------------------------------------------------------- */}
      <div className="dash-hero">
        <HeroStat
          tint="accent"
          lead={{
            label: 'Students placed',
            value: summary.studentsPlaced.toLocaleString(),
            // A head-count, not a coverage claim: 95 companies in the feed
            // only means 95 had a job posting. What a reader needs under the
            // headline is the offer total this figure excludes — one student
            // may hold several of them.
            sublabel: `${summary.offersPlaced.toLocaleString()} offers in total`,
            icon: 'users',
          }}
        />
        <HeroStat
          tint="accent"
          lead={{
            label: 'Companies that placed',
            value: summary.companiesPlacing.toLocaleString(),
            unit: `/ ${summary.companiesTotal.toLocaleString()}`,
            icon: 'building',
            progress: {
              current: summary.companiesPlacing,
              total: Math.max(summary.companiesTotal, summary.companiesPlacing),
            },
          }}
        />
      </div>

      {/* ---------------------------------------------------------------- */}
      {/* ROW 2 — SCOPE: how much of the institute this picture covers.      */}
      {/* Two across, and quieter than the hero above it on purpose — these   */}
      {/* are context for the headline figures, not two more of them.         */}
      {/* ---------------------------------------------------------------- */}
      <section className="ui-stat-card-row" data-cells={2} aria-label="Placement coverage">
        {/* Neither is an X / Y: this feed states no denominator for a stream
            or a campus — see components/ui/StatCard/metricKind.ts for the
            rule. */}
        <StatCard
          label="Streams covered"
          value={summary.streamsCovered.toLocaleString()}
          sublabel="distinct branches with at least one offer"
          icon="layers"
          tint="violet"
        />
        {/* No "campuses total" exists in this feed, so the count stays a
            plain value — a bar would need a denominator nothing states. */}
        <StatCard
          label="Campuses"
          value={summary.campusesCovered.toLocaleString()}
          sublabel="distinct campuses with at least one offer"
          icon="pin"
          tint="teal"
        />
      </section>

      {/* ---------------------------------------------------------------- */}
      {/* ROW 3 — THE MONEY, one step stronger than the scope row. Package   */}
      {/* figures are what a placement user reads for, so these take          */}
      {/* `size="lg"` (34px against 28px) rather than a different surface:     */}
      {/* emphasis by type, never by colour. Split from row 2 so each pair     */}
      {/* gets its own two-column row instead of four tiles being stranded    */}
      {/* behind a hero that already took two.                                */}
      {/* ---------------------------------------------------------------- */}
      <section className="ui-stat-card-row" data-cells={2} aria-label="Package highlights">
        <StatCard
          size="lg"
          label="Highest package"
          /* `lpaFigure` splits the number off `formatLpa` so "LPA" can print
             as its own muted span and "56 LPA" can never wrap mid-figure. */
          value={highestLpa ?? '—'}
          unit={highestLpa ? 'LPA' : undefined}
          sublabel="best disclosed offer among placed students"
          icon="award"
          tint="green"
        />
        <StatCard
          size="lg"
          label="Average package"
          value={averageLpa ?? '—'}
          unit={averageLpa ? 'LPA' : undefined}
          sublabel="average of each student's best offer"
          icon="rupee"
          tint="amber"
        />
      </section>

      {/* ---------------------------------------------------------------- */}
      {/* The record. A tile states 56 LPA; this states WHO paid it and how  */}
      {/* many students got it — the two facts the tile has no room for.     */}
      {/* Rendered only from a row that actually carries a disclosed offer,  */}
      {/* so an empty feed never prints a banner about nothing.              */}
      {/* ---------------------------------------------------------------- */}
      {record && recordLpa ? (
        <CalloutBanner
          icon="award"
          tone="amber"
          eyebrow="Highest package this season"
          title={`${record.company} · ${recordPlaced.toLocaleString()} ${
            recordPlaced === 1 ? 'student' : 'students'
          } placed`}
          figure={recordLpa}
          unit="LPA"
        />
      ) : null}

      {/* ---------------------------------------------------------------- */}
      {/* Breakdown — best-paying companies beside the branch split. The      */}
      {/* left panel now measures money while the right still measures heads,  */}
      {/* so the two DO share a row: each carries its own title, its own unit  */}
      {/* and its own printed figure, and neither sits on the other's axis.    */}
      {/* The package bands keep the full-width money treatment below.         */}
      {/* ---------------------------------------------------------------- */}
      <section className="dash-row" aria-label="Placement breakdown">
        <Card as="section" className="dash-panel" ariaLabel="Top 5 companies by package offered">
          <h2 className="dash-panel__title">Top 5 companies</h2>
          <p className="dash-panel__sub">Ranked by the highest package offered — the same rows the Company-Wise screen lists.</p>
          <ol className="dash-bars">
            {topFive.map((row, index) => (
              <li className="dash-bars__row dash-bars__row--ranked" key={row.company}>
                {/* The <ol> already announces rank to assistive tech, so the
                    numeral is a visual echo only. */}
                <span className="dash-bars__rank" aria-hidden="true">
                  {index + 1}
                </span>
                <Avatar name={row.company} size={30} radius={8} />
                <Link className="dash-bars__link" to="/placements" title={row.company}>
                  {row.company}
                </Link>
                <span className="dash-bars__track" aria-hidden="true">
                  {/* Green: the page's placements hue — shared with the
                      "Highest package" tile and the top-offers strip below.
                      The money ramp also closes in green, but these two
                      charts never share a row, each is titled, and each bar
                      prints its own value, so the hue reads as one family
                      rather than as a shared axis. */}
                  <span
                    className="dash-bars__fill dash-bars__fill--green"
                    style={{ width: `${Math.max(Math.round((disclosedPackage(row) / maxCompany) * 100), 2)}%` }}
                  />
                </span>
                <span className="dash-bars__value">{formatLpa(disclosedPackage(row)) ?? '—'}</span>
              </li>
            ))}
          </ol>
          <Link className="dash-panel__more" to="/placements">
            See every company
            <Icon name="chevron-right" size={15} />
          </Link>
        </Card>

        <Card as="section" className="dash-panel" ariaLabel="Branch-wise placements">
          <h2 className="dash-panel__title">Branch-wise placements</h2>
          <p className="dash-panel__sub">
            Share of {summary.studentsPlaced.toLocaleString()} students placed.
          </p>
          {/* The ring is the illustration; the legend beside it and the
              visually-hidden table inside `DonutChart` are the data — so a
              phone or a screen reader gets every label and share without
              needing a hover target. */}
          <DonutChart
            ariaLabel="Students placed by branch"
            centerValue={summary.studentsPlaced.toLocaleString()}
            centerLabel="placed"
            segments={donutSegments(summary.branchTotals, summary.studentsPlaced)}
          />
        </Card>
      </section>

      {/* ---------------------------------------------------------------- */}
      {/* Money — full width, on its own row. Splitting it from the two      */}
      {/* headcount panels above is what keeps the page's units legible:     */}
      {/* heads up top, rupees here, and no bar chart sharing a row with     */}
      {/* another chart on a different scale.                                */}
      {/* ---------------------------------------------------------------- */}
      {/* The package bands keep the full-width money treatment below. On the
          ARCHIVE this panel is dropped rather than faked: a band breakdown
          cannot be drawn at the authoritative 734-student headline without
          inventing data, so it is absent instead of contradictory. */}
      {summary.bands.length > 0 ? (
        <Card as="section" className="dash-panel" ariaLabel="Placements by package band">
          <h2 className="dash-panel__title">Placements by package band</h2>
          <p className="dash-panel__sub">Students placed, grouped by the package of their best offer.</p>
          <ul className="dash-bars">
            {summary.bands.map((band, index) => (
              <BarRow
                key={band.label}
                label={band.label}
                value={band.students.toLocaleString()}
                pct={Math.round((band.students / maxBand) * 100)}
                /* Ascending ramp: the four bands step teal → accent → indigo →
                   green as the package rises, so a colour alone locates a bar
                   on the scale. Green is the same green as the "Highest
                   package" tile — the top band and the record are the idea. */
                tone={(['teal', 'accent', 'indigo', 'green'] as const)[index] ?? 'accent'}
              />
            ))}
          </ul>
          {summary.undisclosedStudents > 0 ? (
            <p className="dash-panel__foot">
              {summary.undisclosedStudents.toLocaleString()} placed{' '}
              {summary.undisclosedStudents === 1 ? 'student sits' : 'students sit'} with no disclosed package and are
              not counted in a band.
            </p>
          ) : null}
        </Card>
      ) : null}

      {/* ---------------------------------------------------------------- */}
      {/* Highlight strip — recently placed + top offers                   */}
      {/* ---------------------------------------------------------------- */}
      <section className="dash-row dash-row--strip" aria-label="Recent and top offers">
        <Card as="section" className="dash-highlight" ariaLabel="Recently placed">
          <div className="dash-highlight__head">
            <h2 className="dash-highlight__title">Recently placed</h2>
            <Pill tone="accent">Newest offers first</Pill>
          </div>
          {summary.recentCompanies.length === 0 ? (
            <p className="dash-highlight__empty">No dated offers yet.</p>
          ) : (
            <ul className="dash-highlight__list">
              {summary.recentCompanies.map((row) => (
                <CompanyLine
                  key={row.company}
                  row={row}
                  tone="accent"
                  meta={`Last offer ${formatDate(row.lastplacedat)}`}
                />
              ))}
            </ul>
          )}
        </Card>

        <Card as="section" className="dash-highlight" ariaLabel="Top offers">
          <div className="dash-highlight__head">
            <h2 className="dash-highlight__title">Top offers</h2>
            <Pill tone="green">Highest packages</Pill>
          </div>
          {summary.topOffers.length === 0 ? (
            <p className="dash-highlight__empty">No disclosed packages yet.</p>
          ) : (
            <ul className="dash-highlight__list">
              {/* `topOffers` is the full ranked list now, so the strip takes
                  the six it has always shown. */}
              {summary.topOffers.slice(0, 6).map((row) => (
                <CompanyLine
                  key={row.company}
                  row={row}
                  tone="green"
                  meta={`${row.placedstudents.toLocaleString()} placed`}
                />
              ))}
            </ul>
          )}
        </Card>
      </section>

      {/* Footnote in plain words: it exists to stop the two counts on this
          page from being read as each other, so it says what each one counts
          and where it came from rather than describing the query. The archive
          gets its own wording because its headline and its detail feed are
          genuinely two different populations — the source documents that, so
          the page does too rather than papering over it. */}
      <p className="dash-footnote">
        {isHistorical ? (
          <>
            Headline figures are the official {seasonLabel} season summary —{' '}
            {summary.studentsPlaced.toLocaleString()} students placed holding {summary.offersPlaced.toLocaleString()}{' '}
            offers — and the branch split is the snapshot&apos;s own per-branch count, which adds up to that same total.
            Top offers come from the detailed placement list behind the{' '}
            <Link to="/placements">Company-Wise screen</Link>. Package bands and offer dates are not part of the
            archived summary, so they are left off rather than estimated. The archived season has no mailbox or Superset
            feed behind it, so the Email and Superset notices screens are live-only.
          </>
        ) : (
          <>
            Students placed counts a student once, even when they hold offers from more than one company —{' '}
            {summary.studentsPlaced.toLocaleString()} students hold {summary.offersPlaced.toLocaleString()} offers in
            total. The branch split counts each student in their own branch. The package bands, the average and the
            highest package use each student&apos;s best offer, and a student whose offers name no figure is left out of
            those three rather than counted as zero. Top 5 companies and Recently placed come from the company-wise feed
            behind the <Link to="/placements">Company-Wise screen</Link>. Head to{' '}
            <Link to="/email-notices">Email Notices</Link> for the source emails.
          </>
        )}
      </p>
    </div>
  );
}
