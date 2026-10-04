import { Skeleton } from '../../components/common/Skeleton/Skeleton';

/**
 * The loading state — a skeleton of THIS page's layout, not a blank screen.
 *
 * Every block here mirrors a real section (breadcrumb, hero, four KPI tiles,
 * three analytics panels, the split, the activity table), so the layout does
 * not jump when the data lands. Skeleton shapes are `aria-hidden`; the only
 * announcement is the one sentence below, which lives in a polite live region
 * on the page container.
 */
export function CompanyPlacementSkeleton() {
  return (
    <div className="co-skel">
      <span className="sr-only">Loading company placement overview…</span>

      {/* A — breadcrumb */}
      <Skeleton width="lg" height="sm" shape="pill" />

      {/* B — hero */}
      <section className="co-skel__hero" aria-hidden="true">
        <span className="co-skel__mark" />
        <div className="co-skel__id">
          <Skeleton width="sm" height="xs" shape="pill" />
          <Skeleton width="xl" height="lg" shape="pill" />
          <Skeleton width="lg" height="sm" shape="pill" />
        </div>
        <div className="co-skel__actions">
          <Skeleton width="lg" height="md" shape="pill" />
          <Skeleton width="xl" height="md" shape="pill" />
        </div>
      </section>

      {/* C — KPI row */}
      <div className="co-skel__kpis" aria-hidden="true">
        {[0, 1, 2, 3].map((tile) => (
          <div className="co-skel__kpi" key={tile}>
            <span className="co-skel__icon" />
            <Skeleton width="md" height="xl" shape="pill" />
            <Skeleton width="sm" height="sm" shape="pill" />
            <Skeleton width="lg" height="xs" shape="pill" />
          </div>
        ))}
      </div>

      {/* D — analytics */}
      <div className="co-skel__analytics" aria-hidden="true">
        {[0, 1, 2].map((panel) => (
          <div className="co-skel__panel" key={panel}>
            <Skeleton width="lg" height="sm" shape="pill" />
            <Skeleton width="full" height="xl" shape="rect" />
          </div>
        ))}
      </div>

      {/* E — roles table | timeline */}
      <div className="co-split" aria-hidden="true">
        <div className="co-skel__panel">
          <Skeleton width="md" height="sm" shape="pill" />
          <Skeleton width="full" height="lg" shape="rect" />
        </div>
        <div className="co-skel__panel">
          <Skeleton width="md" height="sm" shape="pill" />
          <Skeleton width="full" height="lg" shape="rect" />
        </div>
      </div>

      {/* F — recent activity */}
      <div className="co-skel__panel" aria-hidden="true">
        <Skeleton width="md" height="sm" shape="pill" />
        <div className="co-skel__rows">
          {[0, 1, 2, 3, 4].map((row) => (
            <div className="co-skel__row" key={row}>
              <Skeleton width="md" height="sm" shape="pill" />
              <Skeleton width="lg" height="sm" shape="pill" />
              <Skeleton width="sm" height="sm" shape="pill" />
              <Skeleton width="xl" height="sm" shape="pill" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
