import type { MouseEvent as ReactMouseEvent } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '../../common/Badge/Badge';
import { Button } from '../../common/Button/Button';
import { Icon } from '../../common/Icon/Icon';
import { Avatar } from '../../ui/Avatar/Avatar';
import type { CompanyRow } from '../../../types/dashboard.types';
import { formatDate } from '../../../utils/format';
import { companyKpis, companyLocations, hiringState } from './companyView';
import './CompanyHero.scss';

interface CompanyHeroProps {
  row: CompanyRow;
  /** The click is passed through so the page can record the trigger element. */
  onExploreStudents: (event: ReactMouseEvent<HTMLButtonElement>) => void;
  onViewJobs: (event: ReactMouseEvent<HTMLButtonElement>) => void;
}

/**
 * Breadcrumb + company identity + the two actions.
 *
 * TWO breadcrumb levels, not three: this app has no page between the
 * company list and this one, so a middle "Companies" step would point at the
 * same URL as "Placements" — a depth marker with nothing behind it.
 *
 * `Explore Students` is the PRIMARY button and `View job listings` is `soft`,
 * so the analytical route dominates and the record route stays one keystroke
 * away without competing for attention.
 */
export function CompanyHero({ row, onExploreStudents, onViewJobs }: CompanyHeroProps) {
  const kpis = companyKpis(row);
  const locations = companyLocations(row);
  const hiring = hiringState(row);
  const jobWord = `${row.jobcount} job posting${row.jobcount === 1 ? '' : 's'}`;

  // Locations + the offer window. Job postings, roles and the placed count all
  // earn their own place in the KPI row, so none of them is repeated here.
  const window =
    row.firstplacedat && row.lastplacedat
      ? row.firstplacedat === row.lastplacedat
        ? `Offers ${formatDate(row.firstplacedat)}`
        : `Offers ${formatDate(row.firstplacedat)} – ${formatDate(row.lastplacedat)}`
      : null;

  const meta = [locations.length > 0 ? locations.join(' · ') : null, window].filter(Boolean).join(' · ');

  return (
    <header className="co-hero">
      <nav className="co-hero__crumb" aria-label="Breadcrumb">
        <Link className="co-hero__crumb-link" to="/placements">
          <Icon name="arrow-left" size={14} />
          Placements
        </Link>
        <span className="co-hero__crumb-sep" aria-hidden="true">
          <Icon name="chevron-right" size={13} />
        </span>
        <span className="co-hero__crumb-current" aria-current="page">
          {row.company}
        </span>
      </nav>

      <div className="co-hero__body">
        <div className="co-hero__identity">
          <Avatar name={row.company} size={68} radius={16} className="co-hero__mark" />
          <div className="co-hero__text">
            <p className="co-hero__eyebrow">Company placement overview</p>
            <h1 className="co-hero__name">{row.company}</h1>
            {meta ? <p className="co-hero__meta">{meta}</p> : null}
          </div>
        </div>

        <div className="co-hero__side">
          <div className="co-hero__chips">
            <Badge tone={hiring.active ? 'success' : 'neutral'} dot>
              {hiring.label}
            </Badge>
            <span className="co-hero__chip">
              <strong>{kpis.rolesOffered}</strong> role{kpis.rolesOffered === 1 ? '' : 's'}
            </span>
            <span className="co-hero__chip">
              <strong>{kpis.placed.toLocaleString('en-IN')}</strong> placed
            </span>
          </div>

          <div className="co-hero__actions">
            <Button variant="primary" icon="users" onClick={onExploreStudents}>
              Explore students
            </Button>
            <Button variant="soft" icon="briefcase" onClick={onViewJobs} title={`All ${jobWord}`}>
              View job listings
            </Button>
          </div>
        </div>
      </div>
    </header>
  );
}
