import { useCallback, useEffect, useState } from 'react';
import { ApiError, isAbortError } from '../services/apiClient';
import { fetchCompanyPlacements } from '../services/placementService';
import { useSeason } from '../season/SeasonProvider';
import type { CompanyRow } from '../types/dashboard.types';

/**
 * One company's placement row, resolved from the URL segment.
 *
 * There is no company-detail endpoint and none is invented: the company-wise
 * feed is the ONLY source (GET /api/placements/company-wise), and its `search`
 * is the server's own `ILIKE '%'||search||'%'`, so asking for the display name
 * returns exactly the company the link came from. The page is keyed by the
 * `row.company` value that `/placements` already prints, so a link generated
 * from a row always resolves back to that same row.
 *
 * The extra pass below exists for hand-typed / stale URLs: `fn_norm_company_v1`
 * groups variant spellings and reports `MIN(company)` as the display name, so
 * a URL carrying a variant must still land on the canonical row instead of
 * falling through to "not found".
 */

/** Backend cap — 92 companies today, so one page holds the whole feed. */
const PAGE_SIZE = 100;

interface Scored {
  row: CompanyRow;
  score: number;
}

/** Punctuation-free comparison key, so "JTG (Josh)" == "jtg josh". */
function fold(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]/g, '');
}

/**
 * 3 = exact display name, 2 = same letters once punctuation is dropped,
 * 1 = substring (the server already narrowed to matching names), 0 = no match.
 */
function score(row: CompanyRow, key: string): number {
  const name = (row.company ?? '').trim().toLowerCase();
  if (!name || !key) return 0;
  if (name === key) return 3;
  if (fold(row.company) === fold(key)) return 2;
  if (name.includes(key)) return 1;
  return 0;
}

/** Best row for the key; a single server hit is accepted even at score 0. */
export function pickCompany(items: CompanyRow[], key: string): CompanyRow | null {
  const target = key.trim().toLowerCase();
  let best: Scored | null = null;
  for (const row of items) {
    const value = score(row, target);
    if (value > 0 && (!best || value > best.score)) best = { row, score: value };
  }
  if (best) return best.row;
  return items.length === 1 ? items[0] : null;
}

/** What actually lives in `useState`; `reload` is attached on the way out. */
interface PlacementState {
  row: CompanyRow | null;
  loading: boolean;
  /** The feed answered but no row matched this key — render the 404 view. */
  notFound: boolean;
  error: ApiError | Error | null;
}

export type UseCompanyPlacementState = PlacementState & { reload: () => void };

export function useCompanyPlacement(company: string | undefined): UseCompanyPlacementState {
  const { season } = useSeason();
  const [state, setState] = useState<PlacementState>({
    row: null,
    loading: true,
    notFound: false,
    error: null,
  });
  const [retryToken, setRetryToken] = useState(0);
  const key = (company ?? '').trim();

  useEffect(() => {
    if (!key) {
      setState({ row: null, loading: false, notFound: true, error: null });
      return undefined;
    }

    const controller = new AbortController();
    setState((prev) => ({ row: prev.row, loading: prev.row === null, notFound: false, error: null }));

    fetchCompanyPlacements({ page: 1, pageSize: PAGE_SIZE, search: key, season }, controller.signal)
      .then((page) => {
        if (controller.signal.aborted) return;
        const row = pickCompany(page.items, key);
        setState({
          row,
          loading: false,
          notFound: row === null,
          error: null,
        });
      })
      .catch((caught: unknown) => {
        if (isAbortError(caught) || controller.signal.aborted) return;
        setState((prev) => ({
          row: prev.row,
          loading: false,
          notFound: false,
          error: caught instanceof Error ? caught : new Error('Could not load this company.'),
        }));
      });

    return () => controller.abort();
  }, [key, season, retryToken]);

  const reload = useCallback(() => setRetryToken((token) => token + 1), []);

  return { ...state, reload };
}
