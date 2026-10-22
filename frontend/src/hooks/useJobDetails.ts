import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, isAbortError } from '../services/apiClient';
import { fetchJobDetail } from '../services/jobService';
import { useSeason } from '../season/SeasonProvider';
import type { JobDetail } from '../types/job.types';

interface UseJobDetailsState {
  job: JobDetail | null;
  loading: boolean;
  error: ApiError | Error | null;
  notFound: boolean;
}

/** Loads one job's complete detail (GET /api/jobs/{id}), season-scoped. */
export function useJobDetails(jobId: string | undefined): UseJobDetailsState & { reload: () => void } {
  const { season } = useSeason();
  const [state, setState] = useState<UseJobDetailsState>({ job: null, loading: true, error: null, notFound: false });
  const [retryToken, setRetryToken] = useState(0);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    if (!jobId) {
      setState({ job: null, loading: false, error: new Error('Missing job id.'), notFound: true });
      return () => controller.abort();
    }

    setState({ job: null, loading: true, error: null, notFound: false });

    fetchJobDetail(jobId, controller.signal, season)
      .then((job) => {
        if (controller.signal.aborted) return;
        setState({ job, loading: false, error: null, notFound: false });
      })
      .catch((error: unknown) => {
        if (isAbortError(error) || controller.signal.aborted) return;
        const normalized = error instanceof Error ? error : new Error('Unexpected error while loading the job.');
        const notFound = normalized instanceof ApiError && normalized.httpStatus === 404;
        setState({ job: null, loading: false, error: normalized, notFound });
      });

    return () => controller.abort();
    // `season` is a dependency so a switch re-resolves the id against THIS
    // season's catalogue — a live id answers 404 in the archive instead of
    // quietly showing live data.
  }, [jobId, season, retryToken]);

  const reload = useCallback(() => setRetryToken((token) => token + 1), []);

  return { ...state, reload };
}
