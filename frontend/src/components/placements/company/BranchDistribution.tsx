import './CompanyCharts.scss';

export interface BarDatum {
  label: string;
  value: number;
}

interface BranchDistributionProps {
  rows: BarDatum[];
}

/**
 * PLACEMENT BY BRANCH — horizontal bars.
 *
 * Horizontal, not a pie: six branches with names of wildly different length
 * cannot share a legend without truncation, and a bar carries its own label,
 * its own length and its own number in one line. The bar is scaled to the
 * LARGEST branch rather than to the total, so the biggest branch fills the
 * track and the small ones stay measurable — a share-of-total scale would
 * render "EE-VLSI 1" as a 1% sliver nobody can see.
 */
export function BranchDistribution({ rows }: BranchDistributionProps) {
  const peak = Math.max(1, ...rows.map((row) => row.value));
  const total = rows.reduce((sum, row) => sum + row.value, 0);
  const aria = `Placements by branch: ${rows.map((row) => `${row.label} ${row.value}`).join(', ')}`;

  return (
    <ul className="co-hbars" role="list" aria-label={aria}>
      {rows.map((row) => (
        <li className="co-hbar" key={row.label}>
          <span className="co-hbar__label" title={row.label}>
            {row.label}
          </span>
          <span className="co-hbar__track" aria-hidden="true">
            <span className="co-hbar__fill" style={{ width: `${Math.max(2, (row.value / peak) * 100)}%` }} />
          </span>
          <span className="co-hbar__value">
            {row.value}
            <span className="co-hbar__share">
              {total > 0 ? Math.round((row.value / total) * 100) : 0}%
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}
