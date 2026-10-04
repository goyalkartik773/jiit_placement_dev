import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, isAbortError } from '../services/apiClient';
import { fetchAllJobs } from '../services/jobService';

export interface JobsCatalogue {
  /** EVERY job matching the search — never a single page of them. */
  items: Awaited<ReturnType<typeof fetchAllJobs>>['items'];
  totalCount: number;
  pageSize: number;
  totalPages: number;
  /** False only when the catalogue outgrew the paging ceiling. */
  complete: boolean;
}

export interface UseJobsState {
  data: JobsCatalogue | null;
  /** True only for the first load (no data yet) — drives skeletons. */
  initialLoading: boolean;
  /** True while re-fetching with data already on screen — drives subtle progress. */
  refreshing: boolean;
  error: ApiError | Error | null;
}

/**
 * The job CATALOGUE, not one page of it: `search` goes to the backend
 * (fn_api_select_jobs_v1 supports it), every page behind it is pulled in one
 * pass, and pagination / refinement happen on the client from then on.
 *
 * Why: the toolbar's location, status, category and sort controls filter an
 * array in memory, so they are only truthful over the complete result set.
 * They used to be `disabled` whenever the API capped a page at 100 and the
 * table held 105 — i.e. always — which is what "filters not working" was.
 *
 * Requests are cancelled when the search changes so stale responses never
 * overwrite fresh ones.
 */
export function useJobs(search: string): UseJobsState & { reload: () => void } {
  const [state, setState] = useState<UseJobsState>({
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

    fetchAllJobs({ search }, controller.signal)
      .then((full) => {
        if (controller.signal.aborted) return;
        const { complete, ...data } = full;
        setState({ data: { ...data, complete }, initialLoading: false, refreshing: false, error: null });
      })
      .catch((error: unknown) => {
        if (isAbortError(error) || controller.signal.aborted) return;
        const normalized = error instanceof Error ? error : new Error('Unexpected error while loading jobs.');
        setState((prev) => ({ data: prev.data, initialLoading: false, refreshing: false, error: normalized }));
      });

    return () => controller.abort();
  }, [search, retryToken]);

  const reload = useCallback(() => setRetryToken((token) => token + 1), []);

  return { ...state, reload };
}
