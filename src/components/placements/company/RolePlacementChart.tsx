import { ColumnChart, type ColumnDatum } from './ColumnChart';

interface RolePlacementChartProps {
  rows: ColumnDatum[];
}

/**
 * PLACEMENT PERFORMANCE BY ROLE — the wide report column chart.
 *
 * A named wrapper rather than the raw `ColumnChart`: this one always prints
 * its values (four roles is nothing to fit) and always uses the wide bar
 * variant, which is the decision the caller should not have to repeat.
 */
export function RolePlacementChart({ rows }: RolePlacementChartProps) {
  const aria = `Students placed per role: ${rows.map((row) => `${row.label} ${row.value}`).join(', ')}`;

  return <ColumnChart rows={rows} ariaLabel={aria} showValues variant="bars" />;
}
