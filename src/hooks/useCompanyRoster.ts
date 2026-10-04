import { useCallback, useEffect, useState } from 'react';
import { isAbortError } from '../services/apiClient';
import { fetchPlacedStudents } from '../services/placementService';
import type { PlacedStudent } from '../types/dashboard.types';

/**
 * Every placed student behind ONE company — the union of the company's jobs.
 *
 * This is the single read that feeds three sections at once (the timeline,
 * the recent-activity table and the Explore Students dialog), so no KPI is
 * ever computed by downloading a roster: the header / KPI / analytics numbers
 * all come from the company-wise row instead (see `companyKpis`). What only
 * the student rows can answer — WHEN offers arrived, WHO they were — is what
 * this fetch is for.
 *
 * Existing endpoint, no new API: GET /api/placements/jobs/{jobId}/placed-students
 * once per job (the corpus tops out at 7 jobs for a single company).
 *
 * A job that fails is reported as `partial` rather than failing the page: the
 * other jobs' students are still real and still worth showing. `error` is set
 * only when EVERY job failed, i.e. when there is genuinely nothing to render.
 */

export interface UseCompanyRosterState {
  students: PlacedStudent[];
  loading: boolean;
  /** Hard failure: every job request failed, so no roster exists. */
  error: string | null;
  /** At least one job failed — the figures below are a subset. */
  partial: boolean;
  reload: () => void;
}

/** What actually lives in `useState`; `reload` is attached on the way out. */
interface RosterState {
  students: PlacedStudent[];
  loading: boolean;
  error: string | null;
  partial: boolean;
}

const EMPTY: RosterState = {
  students: [],
  loading: false,
  error: null,
  partial: false,
};

/** Ids compared as a stable string so the effect does not re-fire on identity. */
function keyOf(jobIds: string[]): string {
  return [...jobIds].sort().join('|');
}

export function useCompanyRoster(jobIds: string[]): UseCompanyRosterState {
  const key = keyOf(jobIds);
  const [state, setState] = useState<RosterState>(EMPTY);
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    if (!key) {
      setState(EMPTY);
      return undefined;
    }

    const controller = new AbortController();
    setState((prev) => ({
      students: prev.students,
      loading: true,
      error: null,
      partial: false,
    }));

    const ids = key.split('|').filter(Boolean);

    Promise.all(
      ids.map((id) =>
        fetchPlacedStudents(id, controller.signal).then(
          (result) => ({ ok: true as const, students: result.students }),
          (caught: unknown) => {
            if (isAbortError(caught) || controller.signal.aborted) throw caught;
            return { ok: false as const, students: [] as PlacedStudent[] };
          },
        ),
      ),
    )
      .then((results) => {
        if (controller.signal.aborted) return;
        const failed = results.filter((entry) => !entry.ok).length;
        const students = results.flatMap((entry) => entry.students);
        setState({
          students,
          loading: false,
          // Every job failed -> nothing was read, so this is a real error.
          error: failed > 0 && failed === ids.length ? 'Could not load the placed students for this company.' : null,
          partial: failed > 0 && failed < ids.length,
        });
      })
      .catch((caught: unknown) => {
        if (isAbortError(caught) || controller.signal.aborted) return;
        setState((prev) => ({
          students: prev.students,
          loading: false,
          error: caught instanceof Error ? caught.message : 'Could not load the placed students.',
          partial: false,
        }));
      });

    return () => controller.abort();
  }, [key, retryToken]);

  const reload = useCallback(() => setRetryToken((token) => token + 1), []);

  return { ...state, reload };
}
