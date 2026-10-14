import { Icon, type IconName } from '../../common/Icon/Icon';
import type { EligibilitySummary } from '../../../utils/eligibility';
import './EligibilitySummary.scss';

interface EligibilitySummaryProps {
  summary: EligibilitySummary;
  /** True while a profile re-evaluation is in flight — dims the numbers. */
  busy?: boolean;
}

interface CardSpec {
  key: 'eligible' | 'ineligible' | 'unresolved' | 'total';
  label: string;
  icon: IconName;
  tone: 'success' | 'danger' | 'warning' | 'neutral';
  caption: string;
}

/**
 * The four mutually-exclusive buckets, as company counts (the headline number)
 * with the job-record count shown beneath — the two levels are never summed
 * together. `total` is every distinct company in the filtered set, so the three
 * verdict counts always add up to it by construction.
 */
const CARDS: CardSpec[] = [
  {
    key: 'eligible',
    label: 'Eligible companies',
    icon: 'check-circle',
    tone: 'success',
    caption: 'All recorded criteria met',
  },
  {
    key: 'ineligible',
    label: 'Not eligible',
    icon: 'alert-circle',
    tone: 'danger',
    caption: 'A criterion failed or drive closed',
  },
  {
    key: 'unresolved',
    label: 'Unresolved',
    icon: 'info',
    tone: 'warning',
    caption: 'Missing data — not guessed',
  },
  { key: 'total', label: 'Total companies', icon: 'building', tone: 'neutral', caption: 'In the current filter' },
];

export function EligibilitySummary({ summary, busy = false }: EligibilitySummaryProps) {
  return (
    <div className={`eligibility-summary${busy ? ' is-busy' : ''}`} role="group" aria-label="Eligibility summary">
      {CARDS.map((card) => {
        const companies = summary.companies[card.key];
        const jobs = summary.jobs[card.key];
        return (
          <article key={card.key} className={`eligibility-card eligibility-card--${card.tone}`}>
            <div className="eligibility-card__head">
              <span className="eligibility-card__icon" aria-hidden="true">
                <Icon name={card.icon} size={16} />
              </span>
              <span className="eligibility-card__label">{card.label}</span>
            </div>
            <p className="eligibility-card__value" aria-live="polite">
              {companies}
            </p>
            <p className="eligibility-card__jobs">
              {jobs} job record{jobs === 1 ? '' : 's'}
            </p>
            <p className="eligibility-card__caption">{card.caption}</p>
          </article>
        );
      })}
    </div>
  );
}
