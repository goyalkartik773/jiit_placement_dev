import { DonutChart, type DonutSegment } from '../../ui/DonutChart/DonutChart';
import './CompanyCharts.scss';

interface CampusDistributionProps {
  segments: DonutSegment[];
  /** Centre figure — the placed total the slices add up to. */
  total: number;
}

/**
 * CAMPUS DISTRIBUTION — the ring.
 *
 * A thin `DonutChart` wrapper: the ring draws the parts, the legend beside it
 * prints every label, count and share as text, and the same numbers ship as a
 * visually-hidden table. Three campuses fit the palette without inventing a
 * colour; a fourth and fifth take the system's own tints.
 */
export function CampusDistribution({ segments, total }: CampusDistributionProps) {
  return (
    <DonutChart
      className="co-donut"
      segments={segments}
      centerValue={total.toLocaleString('en-IN')}
      centerLabel="placed"
      ariaLabel={`Campus distribution: ${segments
        .map((segment) => `${segment.label} ${segment.value}`)
        .join(', ')}`}
    />
  );
}
