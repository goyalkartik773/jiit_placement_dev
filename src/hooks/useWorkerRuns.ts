import { useCallback, useEffect, useState } from 'react';
import { ApiError, isAbortError } from '../services/apiClient';
import { getWorkerRuns } from '../services/adminService';
import type { AdminWorkerId, AdminWorkerRunItem, AdminWorkerRunPage } from '../types/admin.types';

/** Rows requested per page — the panel shows a short history, not everything. */
const PAGE_SIZE = 8;

export interface UseWorkerRunsResult {
  items: AdminWorkerRunItem[];
  totalCount: number | null;
  loading: boolean;
  error: string | null;
  /** Re-reads the first page (Retry, or after a control verb changed things). */
  reload: () => void;
}

/**
 * Execution history of one worker, read from the EXISTING `admin_script_runs`
 * feed filtered to that worker's script — one fetch shared by the console's
 * run-context strip and the history list underneath it, so the two can never
 * disagree about which run they are describing.
 */
export function useWorkerRuns(
  worker: AdminWorkerId | null,
  /** Bumped after a control verb, so a freshly opened run appears at once. */
  revision: number,
  onUnauthorized: () => void,
): UseWorkerRunsResult {
  const [page, setPage] = useState<AdminWorkerRunPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  const reload = useCallback(() => setAttempt((value) => value + 1), []);

  useEffect(() => {
    if (!worker) {
      setPage(null);
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    let active = true;
    setLoading(true);

    const load = async (): Promise<void> => {
      try {
        const data = await getWorkerRuns(worker, 1, PAGE_SIZE, controller.signal);
        if (!active) return;
        setPage(data);
        setError(null);
      } catch (err) {
        if (!active || isAbortError(err)) return;
        if (err instanceof ApiError && err.httpStatus === 401) {
          onUnauthorized();
          return;
        }
        setError(err instanceof Error ? err.message : 'Could not read the execution history.');
      } finally {
        if (active) setLoading(false);
      }
    };

    void load();
    return () => {
      active = false;
      controller.abort();
    };
    // onUnauthorized is a stable callback owned by the page.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [worker, revision, attempt]);

  const items = (page?.Items ?? []).filter((item) => Boolean(item?.id ?? item?.script));

  return { items, totalCount: page?.TotalCount ?? null, loading, error, reload };
}
