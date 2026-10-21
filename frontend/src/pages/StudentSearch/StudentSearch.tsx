import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useDebounce } from '../../hooks/useDebounce';
import { useStudentSearch } from '../../hooks/useStudentSearch';
import { Button } from '../../components/common/Button/Button';
import { EmptyState } from '../../components/common/EmptyState/EmptyState';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
import { Icon } from '../../components/common/Icon/Icon';
import { ListSkeleton } from '../../components/common/ListSkeleton/ListSkeleton';
import { SearchField } from '../../components/common/SearchField/SearchField';
import { Pagination } from '../../components/jobs/Pagination/Pagination';
import { Avatar } from '../../components/ui/Avatar/Avatar';
import {
  BRANCH_COLORS,
  badgeColors,
  ctcLabel,
} from '../../components/placements/PlacedStudents/badgePalette';
import { formatINR, formatDate } from '../../utils/format';
import { advertisedCtcFromPosting } from '../../utils/packageInfo';
import type { StudentOffer, StudentSearchRow } from '../../types/dashboard.types';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { ArchivedNote } from '../../season/SeasonLabels';
import { LIVE_SEASON, useSeason } from '../../season/SeasonProvider';
import './StudentSearch.scss';

const DEFAULT_PAGE_SIZE = 20;

/**
 * Search examples. They exist because the box accepts three very different
 * shapes of input, and a reader who does not know that will try a name and
 * assume the other two are unsupported. Each chip states what it is a
 * sample OF, so it teaches rather than decorates.
 */
const EXAMPLES: { label: string; value: string }[] = [
  { label: 'Company', value: 'Infosys' },
  { label: 'Enrolment no.', value: '23103' },
  { label: 'Email', value: '@gmail.com' },
];

interface PackageView {
  text: string;
  tone: 'figure' | 'stipend' | 'none';
  /** Extra sentence for the pill's tooltip — never a second line. */
  note?: string;
}

/**
 * What one offer is worth, and how honest that number is.
 *
 * The order matters, because this screen exists partly to stop a known lie:
 * four of the five Infosys offers carry no figure of their own, and printing
 * "Not disclosed" for them while the posting says 10 + 1, 6.25, 16 and 21 LPA
 * is exactly the complaint that produced the fallback in `packageInfo.ts`.
 * So the offer's own text wins, then the posting's role-matched figure (and
 * the pill says so, rather than letting a reader assume the mail stated it),
 * then a stipend for internships, and only then a real "Not disclosed".
 */
function packageView(offer: StudentOffer): PackageView {
  const fromOwnWords = (offer.ctcraw ?? '').trim() !== '' || offer.ctctotal !== null;
  const advertised = advertisedCtcFromPosting(offer.packageinfo, offer.role, offer.advertised);
  const label = ctcLabel(offer.ctcraw, offer.ctctotal, advertised);

  if (label !== 'Not disclosed') {
    return {
      text: label,
      tone: 'figure',
      note: fromOwnWords
        ? undefined
        : 'The offer email named no figure — this is what the job posting advertises for this role.',
    };
  }

  const stipend = formatINR(offer.stipend);
  if (stipend) return { text: `${stipend}/month`, tone: 'stipend', note: 'Stipend — the offer states no annual CTC.' };

  return { text: 'Not disclosed', tone: 'none', note: 'Neither the offer nor the posting states a figure.' };
}

/** "Placed 30 Sep 2026" / "Offer only" — the second is deliberately vague. */
function outcomeLabel(offer: StudentOffer): string {
  if (offer.placedat) return `Placed ${formatDate(offer.placedat)}`;
  if (offer.employmenttype === 'internship') return 'Internship offer';
  return 'Offer only';
}

function BranchCell({ row }: { row: StudentSearchRow }) {
  const branch = (row.branch ?? '').trim();
  const program = (row.program ?? '').trim();
  const colors = badgeColors(BRANCH_COLORS, branch || program);

  // A chip needs SOMETHING in it; when the email carried neither a branch nor
  // a program (11 rows in the live corpus) the em dash is the honest filler —
  // never a guessed abbreviation.
  const chip = branch || program || '—';
  const sub = program && program !== chip ? program : (row.college ?? '').trim() || null;

  return (
    <td data-label="Branch" className="stu__cell stu__cell--branch">
      <span className="stu__chip" style={{ background: colors.bg, color: colors.text }}>
        {chip}
      </span>
      {sub ? <span className="stu__sub">{sub}</span> : null}
    </td>
  );
}

/**
 * Student search — look a person up by name, enrolment number or email and
 * get back every company they hold an offer from, with the package for each.
 *
 * The server pages STUDENTS, not offers, so one person's companies can never
 * straddle two pages; `offers` is the array that rides along. Nothing is
 * filtered or sorted here beyond the browser's own needs — search, paging and
 * ordering all belong to `fn_api_select_student_search_v1`.
 */
export function StudentSearch() {
  useDocumentTitle('Student Search');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);
  const [searchInput, setSearchInput] = useState('');

  const debouncedSearch = useDebounce(searchInput, 400);
  const search = debouncedSearch.trim();

  const { data, initialLoading, refreshing, error, reload } = useStudentSearch(page, pageSize, search);
  const { isHistorical, setSeason } = useSeason();

  const items = useMemo(() => data?.items ?? [], [data]);

  const runExample = (value: string) => {
    setSearchInput(value);
    setPage(1);
  };

  const heading = search ? `Students matching "${search}"` : 'Student search';
  const countLabel = data
    ? `${data.totalCount} ${data.totalCount === 1 ? 'student' : 'students'} found`
    : 'Searching the student directory...';

  return (
    <div className="page stu-page">
      {/* ----- Page head ----- */}
      <section className="page-head">
        <div className="page-head__text">
          <p className="page-head__eyebrow">Placements - offer students and their companies</p>
          <h1 className="page-head__title">{heading}</h1>
          <p className="page-head__count" aria-live="polite">
            {countLabel}
            {refreshing ? <span className="page-head__refreshing"> Updating...</span> : null}
          </p>
        </div>
      </section>

      {/* The archive says so in words before a single figure is read. */}
      {isHistorical ? <ArchivedNote onSwitchToLive={() => setSeason(LIVE_SEASON)} /> : null}

      {/* ----- Toolbar ----- */}
      <section className="stu-page__toolbar" aria-label="Search students">
        <SearchField
          value={searchInput}
          onChange={(value) => {
            setSearchInput(value);
            setPage(1);
          }}
          label="Search students by name, enrolment number, email or company"
          placeholder="Name, enrolment no., email or company..."
          id="stu-search"
        />
        <p className="stu-page__hint">
          <Icon name="info" size={14} />
          Matches the student&apos;s name, enrolment number and email, plus the company. Every offer the student holds is
          shown, not only the one that matched.
        </p>

        {!search ? (
          <div className="stu-page__examples" role="group" aria-label="Search examples">
            <span className="stu-page__examples-label">Try</span>
            {EXAMPLES.map((example) => (
              <button
                key={example.value}
                type="button"
                className="stu-page__example"
                onClick={() => runExample(example.value)}
              >
                <span className="stu-page__example-key">{example.label}</span>
                {example.value}
              </button>
            ))}
          </div>
        ) : null}
      </section>

      {/* ----- Result states ----- */}
      {error && data ? (
        <p className="stu-page__banner" role="alert">
          <span>Refresh failed - showing the previously loaded students. {error.message}</span>
          <Button variant="soft" size="sm" icon="refresh" onClick={reload}>
            Retry
          </Button>
        </p>
      ) : null}

      {error && !data ? (
        <ErrorState title="Could not load students" message={error.message} onRetry={reload} />
      ) : initialLoading ? (
        <ListSkeleton count={6} label="Loading students" />
      ) : items.length === 0 ? (
        search ? (
          <EmptyState
            title="No matching students"
            description={`Nothing matched "${search}". Try a partial enrolment number, an email domain, or a company name.`}
            action={
              <Button variant="primary" icon="x" onClick={() => setSearchInput('')}>
                Clear search
              </Button>
            }
          />
        ) : (
          <EmptyState
            title="No students recorded yet"
            description="Students appear here as soon as an offer or a placement email has been processed."
          />
        )
      ) : (
        <div className={`stu-page__panel${refreshing ? ' is-refreshing' : ''}`} aria-busy={refreshing || undefined}>
          <table className="stu-table">
            <caption className="sr-only">
              Students matching the current search, with the branch they study and every company they hold an offer
              from.
            </caption>
            <thead>
              <tr>
                <th scope="col" className="stu-table__th stu-table__th--id">
                  Student
                </th>
                <th scope="col" className="stu-table__th stu-table__th--branch">
                  Branch
                </th>
                <th scope="col" className="stu-table__th stu-table__th--offers">
                  Offers
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((row, index) => (
                <StudentRow key={row.rollno ?? `${row.studentname ?? ''}-${index}`} row={row} />
              ))}
            </tbody>
          </table>
        </div>
      )}

      {data && data.totalCount > 0 ? (
        <Pagination
          page={page}
          totalPages={data.totalPages}
          pageSize={data.pageSize}
          totalCount={data.totalCount}
          itemCount={items.length}
          disabled={refreshing}
          noun="student"
          onPageChange={setPage}
          onPageSizeChange={(size) => {
            setPageSize(size);
            setPage(1);
          }}
        />
      ) : null}
    </div>
  );
}

function StudentRow({ row }: { row: StudentSearchRow }) {
  const name = (row.studentname ?? '').trim();
  const email = (row.email ?? '').trim();
  const rollno = row.rollno;
  const multi = row.offers.length > 1;

  return (
    <tr className="stu-row">
      <td data-label="Student" className="stu__cell stu__cell--id">
        <div className="stu__person">
          <Avatar name={name || rollno} size={44} radius={13} />
          <div className="stu__ident">
            <span className="stu__name">{name || 'Name not recorded'}</span>
            {/* The roll is the primary key a reader scans for, so it gets its
                own line rather than sitting inline with the email. Null is a
                real state (16 roll-less MCA / BCA rows) and reads as a dash. */}
            <span className="stu__roll">{rollno ?? '—'}</span>
            {email ? (
              <a className="stu__mail" href={`mailto:${email}`} title={email}>
                {email}
              </a>
            ) : null}
          </div>
          {multi ? (
            <span className="stu__count" title={`${row.offers.length} companies`}>
              {row.offers.length}
            </span>
          ) : null}
        </div>
      </td>

      <BranchCell row={row} />

      <td data-label="Offers" className="stu__cell stu__cell--offers">
        <ul className="stu__offers">
          {row.offers.map((offer, index) => {
            const view = packageView(offer);
            const company = (offer.company ?? '').trim() || 'Company not named';
            // Only a PLACEMENT row carries a job id, and `/placements/:company`
            // is keyed on that job's own spelling — an offer-only row's company
            // comes from `companies.name`, which may spell it differently, so
            // it is text rather than a link that could dead-end.
            const companyKey = offer.jobid ? company : null;

            return (
              <li className="stu-offer" key={`${offer.jobid ?? offer.offeremailid ?? 'o'}-${index}`}>
                <Avatar name={company} size={34} radius={10} className="stu-offer__mark" />

                <div className="stu-offer__body">
                  <span className="stu-offer__company">
                    {companyKey ? (
                      <Link to={`/placements/${encodeURIComponent(companyKey)}`}>{company}</Link>
                    ) : (
                      company
                    )}
                    {offer.employmenttype === 'internship' ? <span className="stu-offer__kind">Internship</span> : null}
                  </span>
                  <span className="stu-offer__meta">
                    {offer.role ? <span className="stu-offer__role">{offer.role}</span> : null}
                    <span className="stu-offer__outcome">{outcomeLabel(offer)}</span>
                  </span>
                </div>

                <div className="stu-offer__aside">
                  <span className={`stu-offer__pkg stu-offer__pkg--${view.tone}`} title={view.note}>
                    {view.text}
                  </span>
                  {offer.offeremailid ? (
                    <Link
                      className="stu-offer__mail"
                      to={`/email-notices?notice=${encodeURIComponent(offer.offeremailid)}`}
                      title="Open the offer email"
                      aria-label={`Open the offer email for ${company}`}
                    >
                      <Icon name="mail" size={16} />
                    </Link>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ul>
      </td>
    </tr>
  );
}
