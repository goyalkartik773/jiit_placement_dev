import { useLocation } from 'react-router-dom';
import { SeasonSwitcher } from './SeasonSwitcher';
import './SeasonSwitcher.scss';

/**
 * Fixed top-right host for the season switcher.
 *
 * A season/workspace switch belongs at the top-right of the shell, where every
 * SaaS product puts it — visible on every screen, not buried at the bottom of a
 * nav rail. It is hidden on the admin console (`/admin*`), which is
 * season-agnostic: those screens read live operational tables and GA4 usage,
 * never a placement season, so a season switch there would be a no-op that
 * only restyles the accent.
 */
export function SeasonDock() {
  const { pathname } = useLocation();
  if (pathname.startsWith('/admin')) return null;

  return (
    <div className="season-dock">
      <SeasonSwitcher />
    </div>
  );
}
