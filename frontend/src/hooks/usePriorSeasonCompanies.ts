import { useEffect, useMemo, useState } from 'react';
import { fetchHistCompanyNames } from '../services/placementService';
import { HISTORICAL_SEASON } from '../season/seasonConstants';
import { useSeason } from '../season/SeasonProvider';

/** Case/space-insensitive key so "ZS  Associates" and "zs associates" match. */
export function normalizeCompany(name: string): string {
  return name.toLowerCase().replace(/\s+/g, ' ').trim();
}

/**
 * The set of company names that appear in the ARCHIVED (2025-26) season, for
 * cross-referencing against the live list. Live mode only: on the archive the
 * companies ARE last season's, so a "also hired last year" badge is meaningless
 * there and this hook returns an empty set.
 *
 * This is a read-only ANNOTATION. It fetches a lightweight name list from a
 * hist-only endpoint; the live API response is untouched, and a failed fetch
 * degrades gracefully (no badges, the live page still works).
 */
export function usePriorSeasonCompanies(): Set<string> {
  const { isHistorical } = useSeason();
  const [names, setNames] = useState<string[]>([]);

  useEffect(() => {
    // Archive: no badge, no fetch. Live: pull last season's names once.
    if (isHistorical) {
      setNames([]);
      return;
    }

    const controller = new AbortController();
    let alive = true;

    fetchHistCompanyNames(HISTORICAL_SEASON, controller.signal)
      .then((result) => {
        if (alive) setNames(result);
      })
      .catch(() => {
        // Degrade to "no badges" rather than breaking the live page.
      });

    return () => {
      alive = false;
      controller.abort();
    };
  }, [isHistorical]);

  return useMemo(() => new Set(names.map(normalizeCompany)), [names]);
}
