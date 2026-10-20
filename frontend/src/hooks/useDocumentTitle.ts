import { useEffect } from 'react';

const BRAND = 'JIIT Placement';

/**
 * Sets the document title for the lifetime of the calling page component:
 * "<Title> · JIIT Placement".
 *
 * Deliberately called from each page rather than from MainLayout: the
 * layout owns chrome, not page identity, and keeping the call next to the
 * route's own heading means a new route cannot ship with a stale tab
 * title. The static `<title>` in index.html stays as the pre-hydration
 * fallback.
 */
export function useDocumentTitle(title: string): void {
  useEffect(() => {
    document.title = title ? `${title} · ${BRAND}` : BRAND;
  }, [title]);
}
