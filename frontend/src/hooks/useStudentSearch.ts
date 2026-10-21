import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, isAbortError } from '../services/apiClient';
import { fetchStudentSearch, type FetchedStudentSearch } from '../services/placementService';
import { useSeason } from '../season/SeasonProvider';

export interface UseStudentSearchState {
  data: FetchedStudentSearch | null;
  /** True only for the first load (no data yet) - drives skeletons. */
  initialLoading: boolean;
  /** True while re-fetching with data already on screen - drives subtle progress. */
  refreshing: boolean;
  error: ApiError | Error | null;
}

/**
 * Student directory: page, pageSize and search are sent to the backend.
 *
 * Requests are aborted when the parameters change, so a slow response for
 * "23103" can never paint over the results for "23103072" — which is the one
 * failure mode a type-ahead search cannot ship with.
 */
export function useStudentSearch(
  page: number,
  pageSize: number,
  search: string,
): UseStudentSearchState & { reload: () => void } {
  const { season } = useSeason();
  const [state, setState] = useState<UseStudentSearchState>({
    data: null,
    initialLoading: true,
    refreshing: false,
    error: null,
  });
  const [retryToken, setRetryToken] = useState(0);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setState((prev) => ({
      data: prev.data,
      initialLoading: prev.data === null,
      refreshing: prev.data !== null,
      error: null,
    }));

    fetchStudentSearch({ page, pageSize, search, season }, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setState({ data, initialLoading: false, refreshing: false, error: null });
      })
      .catch((error: unknown) => {
        if (isAbortError(error) || controller.signal.aborted) return;
        const normalized = error instanceof Error ? error : new Error('Unexpected error while loading students.');
        setState((prev) => ({ data: prev.data, initialLoading: false, refreshing: false, error: normalized }));
      });

    return () => controller.abort();
  }, [page, pageSize, search, season, retryToken]);

  const reload = useCallback(() => setRetryToken((token) => token + 1), []);

  return { ...state, reload };
}
