import { useEffect, useMemo, useState } from 'react';
import { Icon } from '../components/common/Icon/Icon';
import { ApiError, isAbortError } from '../services/apiClient';
import { fetchHiredWithoutPosting, type HiredWithoutPostingRow } from '../services/placementService';
import { useSeason } from './SeasonProvider';
import './HiredWithoutPosting.scss';

/** How many rows the list shows before it starts scrolling. */
const PREVIEW_ROWS = 8;

/**
 * "Also hired in the season (no archived posting)" — the archived Jobs page's
 * honesty bridge.
 *
 * The job grid above lists the snapshot's real POSTINGS (hist.jobs — 76
 * companies). But the placement records (hist.companies) cover many MORE
 * companies — firms that hired students yet whose posting was never captured.
 * This block lists exactly those, clearly fenced off from the job cards so a
 * reader never mistakes an OUTCOME (who hired) for a POSTING (what was
 * advertised).
 *
 * HONESTY RULES this component enforces:
 *  - It renders ONLY in the historical season. In the live season it returns
 *    null — the live feed has no such frozen outcome list, and showing one
 *    would be fabricating data.
 *  - It shows only what the snapshot recorded (company, students placed,
 *    package, roles). No eligibility, deadline, description or "apply" link,
 *    because none of that exists for these companies.
 *
 * The season comes from context; the fetch re-runs only for the archive.
 */
export function HiredWithoutPosting() {
  const { season, isHistorical } = useSeason();
  const [rows, setRows] = useState<HiredWithoutPostingRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | Error | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [query, setQuery] = useState('');

  useEffect(() => {
    // Live season has no such list — never fetch, never render.
    if (!isHistorical) {
      setRows([]);
      setError(null);
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchHiredWithoutPosting(season, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setRows(data);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted || isAbortError(err)) return;
        setError(err);
        setLoading(false);
      });

    return () => controller.abort();
  }, [season, isHistorical]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter(
      (r) =>
        r.company.toLowerCase().includes(q) ||
        (r.roles ?? '').toLowerCase().includes(q),
    );
  }, [rows, query]);

  const visible = expanded ? filtered : filtered.slice(0, PREVIEW_ROWS);

  if (!isHistorical) return null;

  const total = rows.length;
  const fmtPkg = (n: number | null) => (n == null ? null : `₹${n.toFixed(2)} LPA`);

  return (
    <section className="hired-noposting" aria-labelledby="hired-noposting-title">
      <header className="hired-noposting__head">
        <span className="hired-noposting__badge" aria-hidden="true">
          <Icon name="building" size={18} />
        </span>
        <div className="hired-noposting__intro">
          <h2 id="hired-noposting-title" className="hired-noposting__title">
            Also hired in {season === '202526' ? '2025–26' : season}{' '}
            <span className="hired-noposting__subtitle">(no archived posting)</span>
          </h2>
          <p className="hired-noposting__note">
            These companies appear in the season&apos;s placement records but have no captured job
            posting above — their roles were filled without a posting surviving in this snapshot.
            Shown are the real outcomes only (company, students placed, package, roles), never a
            posting.
          </p>
        </div>
        {total > 0 ? (
          <span className="hired-noposting__count">{total} companies</span>
        ) : null}
      </header>

      {loading ? (
        <div className="hired-noposting__state" role="status">
          Loading placement records…
        </div>
      ) : error ? (
        <div className="hired-noposting__state hired-noposting__state--error" role="alert">
          Could not load the hired-without-posting list. {error.message}
        </div>
      ) : total === 0 ? (
        <div className="hired-noposting__state">
          Every company with a placement record also has an archived posting.
        </div>
      ) : (
        <>
          {total > PREVIEW_ROWS ? (
            <div className="hired-noposting__search">
              <Icon name="search" size={14} />
              <input
                type="text"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setExpanded(true);
                }}
                placeholder="Filter by company or role…"
                aria-label="Filter hired companies by name or role"
              />
            </div>
          ) : null}

          <ul className="hired-noposting__list">
            {visible.map((row) => {
              const pkg = fmtPkg(row.avgpackage);
              const moreRoles =
                row.rolecount != null && row.roles
                  ? row.roles.split(' · ').length < row.rolecount
                  : false;
              return (
                <li key={row.company} className="hired-noposting__row">
                  <span className="hired-noposting__company">{row.company}</span>
                  <span className="hired-noposting__meta">
                    {row.studentsplaced != null ? (
                      <span className="hired-noposting__placed">
                        <Icon name="users" size={12} />
                        {row.studentsplaced} placed
                      </span>
                    ) : null}
                    {pkg ? <span className="hired-noposting__pkg">{pkg}</span> : null}
                  </span>
                  {row.roles ? (
                    <span className="hired-noposting__roles">
                      {row.roles}
                      {moreRoles ? ` · +${row.rolecount! - row.roles.split(' · ').length} more` : ''}
                    </span>
                  ) : null}
                </li>
              );
            })}
            {filtered.length === 0 ? (
              <li className="hired-noposting__state">No company matched “{query}”.</li>
            ) : null}
          </ul>

          {!expanded && filtered.length > PREVIEW_ROWS ? (
            <button
              type="button"
              className="hired-noposting__more"
              onClick={() => setExpanded(true)}
            >
              Show all {filtered.length} companies
              <Icon name="chevron-down" size={14} />
            </button>
          ) : null}
        </>
      )}
    </section>
  );
}
