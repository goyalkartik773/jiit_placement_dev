import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, isAbortError } from '../services/apiClient';

export interface AnalyticsSectionState<T> {
  data: T | null;
  /** First load with nothing on screen yet — drives skeletons. */
  initialLoading: boolean;
  /** Re-fetch while data is already visible — drives the refresh affordance. */
  refreshing: boolean;
  error: string | null;
  reload: () => void;
}

interface FetchArgs {
  signal: AbortSignal;
}

/**
 * One independent analytics section: its own request, its own abort, its own
 * error and its own Retry. The dashboard deliberately does NOT hoist these into
 * a single state — if GA4 fails on one dimension the rest of the screen must
 * keep working (spec: partial failure must not blank the page).
 *
 * Pattern is the cancellable one used by `useAdminOverview`: one
 * AbortController per effect, aborted on unmount or dependency change, and 401
 * reported exactly once upward so the console can drop the session.
 */
export function useAnalyticsSection<T>(
  enabled: boolean,
  fetcher: (args: FetchArgs) => Promise<T>,
  key: string,
  onUnauthorized: () => void,
): AnalyticsSectionState<T> {
  const [state, setState] = useState<{
    data: T | null;
    initialLoading: boolean;
    refreshing: boolean;
    error: string | null;
  }>({ data: null, initialLoading: enabled, refreshing: false, error: null });
  const [retryToken, setRetryToken] = useState(0);

  // Always call the freshest callback (it closes over the current token).
  const onUnauthorizedRef = useRef(onUnauthorized);
  useEffect(() => {
    onUnauthorizedRef.current = onUnauthorized;
  }, [onUnauthorized]);

  const fetcherRef = useRef(fetcher);
  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  useEffect(() => {
    if (!enabled) {
      setState({ data: null, initialLoading: false, refreshing: false, error: null });
      return;
    }

    const controller = new AbortController();
    setState((previous) => ({
      data: previous.data,
      initialLoading: previous.data === null,
      refreshing: previous.data !== null,
      error: null,
    }));

    fetcherRef.current({ signal: controller.signal })
      .then((data) => {
        if (controller.signal.aborted) return;
        setState({ data, initialLoading: false, refreshing: false, error: null });
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted || isAbortError(caught)) return;
        if (caught instanceof ApiError && caught.httpStatus === 401) {
          onUnauthorizedRef.current();
          return;
        }
        const message = caught instanceof Error ? caught.message : 'Analytics could not be loaded.';
        setState((previous) => ({
          data: previous.data,
          initialLoading: false,
          refreshing: false,
          error: message,
        }));
      });

    return () => controller.abort();
  }, [enabled, key, retryToken]);

  const reload = useCallback(() => setRetryToken((value) => value + 1), []);

  return { ...state, reload };
}

/**
 * Realtime polling on top of the same section state.
 *
 * The interval is deliberately calm: 30 s matches GA4's own realtime cadence,
 * so a faster poll would buy nothing but quota. Polling pauses while the tab is
 * hidden — an analytics widget should never keep working for a closed laptop
 * lid — and pauses while a request is in flight, so a slow GA4 cannot stack
 * overlapping calls.
 */
export function useAnalyticsRealtime<T>(
  enabled: boolean,
  fetcher: (args: FetchArgs) => Promise<T>,
  intervalMs: number,
  onUnauthorized: () => void,
): AnalyticsSectionState<T> {
  const section = useAnalyticsSection(enabled, fetcher, 'realtime', onUnauthorized);
  const { reload } = section;

  const [hidden, setHidden] = useState(false);

  // Polling stops while the tab is hidden — an analytics widget should never
  // keep calling GA4 for a lid that is closed — and resumes with one fresh
  // read the moment the tab comes back, so the number is never stale.
  useEffect(() => {
    if (!enabled) return;

    const onVisibility = () => {
      const nowHidden = document.visibilityState === 'hidden';
      setHidden(nowHidden);
      if (!nowHidden) reload();
    };

    onVisibility();
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, [enabled, reload]);

  // One request per tick, and never overlapping: a slow GA4 must not be able to
  // stack calls, so the next tick is skipped while a response is outstanding.
  const inFlight = useRef(false);
  useEffect(() => {
    if (!enabled || hidden) return;

    const timer = window.setInterval(() => {
      if (inFlight.current) return;
      inFlight.current = true;
      reload();
      window.setTimeout(() => {
        inFlight.current = false;
      }, 1_000);
    }, intervalMs);

    return () => window.clearInterval(timer);
  }, [enabled, hidden, intervalMs, reload]);

  return section;
}
