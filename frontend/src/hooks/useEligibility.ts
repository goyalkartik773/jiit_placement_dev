import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, isAbortError } from '../services/apiClient';
import { fetchEligibility, type EligibilityParams } from '../services/eligibilityService';
import { useSeason } from '../season/SeasonProvider';
import type { EligibilityData } from '../types/eligibility.types';

export interface UseEligibilityState {
  data: EligibilityData | null;
  /** True only while nothing is on screen yet — drives skeletons. */
  initialLoading: boolean;
  /** True while re-fetching with data already on screen — subtle progress. */
  refreshing: boolean;
  error: ApiError | Error | null;
}

/**
 * Loads the evaluated catalogue for ONE COMPLETE student profile.
 *
 * The profile is mandatory server-side, so this hook fetches only when a
 * complete profile has been applied (`null` = "fill your profile" state — no
 * request is made at all). The verdicts themselves are computed server-side;
 * this hook only fetches and manages the request lifecycle. It re-runs when
 * the APPLIED profile changes (not on every keystroke — the page owns the
 * draft state and applies explicitly), and cancels stale requests so an older
 * response never overwrites a newer one.
 */
export function useEligibility(applied: EligibilityParams | null): UseEligibilityState & { reload: () => void } {
  const { season } = useSeason();
  const [state, setState] = useState<UseEligibilityState>({
    data: null,
    initialLoading: false,
    refreshing: false,
    error: null,
  });
  const [retryToken, setRetryToken] = useState(0);
  const abortRef = useRef<AbortController | null>(null);

  // Stable key so a new object with the same values does not re-trigger a fetch.
  const key = applied
    ? `${applied.cgpa}|${applied.course}|${applied.program}|${applied.classx}|${applied.classxii}|${applied.gapyear}`
    : '';

  useEffect(() => {
    if (!applied) {
      // Cleared profile (Reset): clear whatever was on screen as well.
      setState((prev) =>
        prev.data === null && prev.error === null
          ? prev
          : { data: null, initialLoading: false, refreshing: false, error: null },
      );
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setState((prev) => ({
      data: prev.data,
      initialLoading: prev.data === null,
      refreshing: prev.data !== null,
      error: null,
    }));

    fetchEligibility(applied, controller.signal, season)
      .then((data) => {
        if (controller.signal.aborted) return;
        setState({ data, initialLoading: false, refreshing: false, error: null });
      })
      .catch((error: unknown) => {
        if (isAbortError(error) || controller.signal.aborted) return;
        const normalized = error instanceof Error ? error : new Error('Unexpected error while loading eligibility.');
        setState((prev) => ({ data: prev.data, initialLoading: false, refreshing: false, error: normalized }));
      });

    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
    // `season` is a dependency so a switch re-evaluates the SAME profile over
    // THIS season's recorded rules — the archived batch's jobs, never the
    // live catalogue.
  }, [key, season, retryToken]);

  const reload = useCallback(() => setRetryToken((token) => token + 1), []);

  return { ...state, reload };
}
