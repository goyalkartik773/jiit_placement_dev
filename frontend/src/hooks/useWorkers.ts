import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, isAbortError } from '../services/apiClient';
import { getWorkers } from '../services/adminService';
import type { AdminWorkersOverview } from '../types/admin.types';

/**
 * Roster poll interval. Deliberately slow (and never used for log lines —
 * those arrive over SSE): this is a status refresh, not a busy-wait, and the
 * page stays fully read-only when no browser is open.
 */
const REFRESH_MS = 10_000;

export interface WorkersState {
  overview: AdminWorkersOverview | null;
  /** True only while there is nothing to show yet — drives the skeletons. */
  initialLoading: boolean;
  /** Re-fetching with data already on screen — drives the refresh button. */
  refreshing: boolean;
  error: string | null;
  reload: () => void;
}

/**
 * GET /api/admin/workers on a slow loop, with the same cancellable pattern
 * as useAdminOverview: one AbortController per cycle, aborted on unmount or
 * sign-out, 401s reported upward so the session drops exactly once.
 *
 * A failed refresh keeps the previous roster on screen instead of blanking
 * it — the last known state is still the last known state.
 */
export function useWorkers(enabled: boolean, onUnauthorized: () => void): WorkersState {
  const [overview, setOverview] = useState<AdminWorkersOverview | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  // Always call the freshest callback (it closes over the current session).
  const onUnauthorizedRef = useRef(onUnauthorized);
  useEffect(() => {
    onUnauthorizedRef.current = onUnauthorized;
  }, [onUnauthorized]);

  const reload = useCallback(() => setTick((value) => value + 1), []);

  useEffect(() => {
    if (!enabled) {
      setOverview(null);
      setError(null);
      setRefreshing(false);
      return;
    }

    let active = true;
    const controller = new AbortController();
    let first = true;

    const load = async (): Promise<void> => {
      if (!first) setRefreshing(true);
      first = false;

      try {
        const data = await getWorkers(controller.signal);
        if (!active) return;
        setOverview(data);
        setError(null);
      } catch (err) {
        if (!active || isAbortError(err)) return;
        if (err instanceof ApiError && err.httpStatus === 401) {
          onUnauthorizedRef.current();
          return;
        }
        setError(err instanceof Error ? err.message : 'Could not read the workers.');
      } finally {
        if (active) setRefreshing(false);
      }
    };

    void load();
    const timer = window.setInterval(() => {
      void load();
    }, REFRESH_MS);

    return () => {
      active = false;
      controller.abort();
      window.clearInterval(timer);
    };
  }, [enabled, tick]);

  return {
    overview,
    initialLoading: enabled && overview === null && error === null,
    refreshing: refreshing && overview !== null,
    error,
    reload,
  };
}
