import type { IconName } from '../../common/Icon/Icon';
import { Icon } from '../../common/Icon/Icon';
import type { CompanyRow } from '../../../types/dashboard.types';
import { lpaFigure } from '../../../utils/format';
import { companyKpis, type CompanyKpiValues } from './companyView';
import './CompanyKpis.scss';

/** One tile of the KPI row. `value` is the figure; `unit` never wraps with it. */
export interface KpiMetric {
  key: string;
  label: string;
  value: string;
  unit?: string;
  sub: string;
  icon: IconName;
  tint: 'accent' | 'green' | 'violet' | 'teal';
  /** Pending figure: prints an em dash and tells AT the number is not in yet. */
  busy?: boolean;
}

interface CompanyKpisProps {
  row: CompanyRow;
}

/**
 * The four compact KPI blocks under the hero.
 *
 * Each tile is a white surface with one hairline, a 12px radius and a small
 * tinted icon container — the number is the only thing at display scale, so a
 * row of four reads as one instrument panel rather than four billboards.
 *
 * No comparison line is printed: this feed carries no prior season, so a
 * "vs last season" figure would have to be invented.
 */
export function buildKpis(row: CompanyRow): KpiMetric[] {
  const data: CompanyKpiValues = companyKpis(row);
  const rupee = data.highestCtc === null ? null : lpaFigure(data.highestCtc);

  const campusSub =
    data.campuses.length > 0
      ? data.campuses.slice(0, 3).join(' · ') + (data.campuses.length > 3 ? ` +${data.campuses.length - 3} more` : '')
      : 'No campus breakdown yet';

  return [
    {
      key: 'placed',
      label: 'Students placed',
      value: data.placed.toLocaleString('en-IN'),
      sub: data.lastOffer ? `Last offer ${data.lastOffer}` : 'No offers recorded yet',
      icon: 'users',
      tint: 'accent',
    },
    {
      key: 'ctc',
      label: 'Highest CTC',
      value: rupee === null ? '—' : `₹${rupee}`,
      unit: rupee === null ? undefined : 'LPA',
      sub: rupee === null ? 'No package disclosed' : 'Across roles and job postings',
      icon: 'rupee',
      tint: 'green',
    },
    {
      key: 'roles',
      label: 'Roles offered',
      value: String(data.rolesOffered),
      sub: data.rolesOffered > 0 ? `${data.jobPostings} job posting${data.jobPostings === 1 ? '' : 's'}` : 'No roles mapped yet',
      icon: 'tag',
      tint: 'violet',
    },
    {
      key: 'campuses',
      label: 'Campuses',
      value: String(data.campuses.length),
      sub: campusSub,
      icon: 'building',
      tint: 'teal',
    },
  ];
}

export function CompanyKpis({ row }: CompanyKpisProps) {
  const items = buildKpis(row);

  return (
    <section className="co-kpis" aria-label="Placement summary">
      {items.map((item) => (
        <article className="co-kpi" key={item.key} aria-busy={item.busy ? 'true' : undefined}>
          <span className={`co-kpi__icon co-kpi__icon--${item.tint}`} aria-hidden="true">
            <Icon name={item.icon} size={17} />
          </span>
          <p className="co-kpi__value">
            {item.value}
            {item.unit ? <span className="co-kpi__unit">{item.unit}</span> : null}
          </p>
          <p className="co-kpi__label">{item.label}</p>
          <p className="co-kpi__sub">{item.sub}</p>
        </article>
      ))}
    </section>
  );
}
