import type { ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import { useSeason } from './SeasonProvider';

/**
 * Guards a live-only route (Email Notices, Superset Notices).
 *
 * The archived 2025–26 season was imported from a placement snapshot that has
 * no mailbox and no Superset feed behind it — there is genuinely no data for
 * those screens. So rather than showing empty lists, the archive OMITS them:
 * the nav hides the whole "Signals" group, and a direct URL to either screen
 * lands back on the dashboard instead of a hollow page.
 */
export function LiveSeasonOnly({ children }: { children: ReactNode }) {
  const { isHistorical } = useSeason();
  if (isHistorical) return <Navigate to="/" replace />;
  return <>{children}</>;
}
