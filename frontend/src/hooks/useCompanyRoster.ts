import { useCallback, useEffect, useState } from 'react';
import { isAbortError } from '../services/apiClient';
import { fetchCompanyRoster, fetchPlacedStudents } from '../services/placementService';
import { useSeason } from '../season/SeasonProvider';
import type { PlacedStudent } from '../types/dashboard.types';

/**
 * Every placed student behind ONE company.
 *
 * This is the single read that feeds three sections at once (the timeline,
 * the recent-activity table and the Explore Students dialog), so no KPI is
 * ever computed by downloading a roster: the header / KPI / analytics numbers
 * all come from the company-wise row instead (see `companyKpis`). What only
 * the student rows can answer — WHO they were — is what this fetch is for.
 *
 * SEASONS take two different routes to the same shape:
 *
 *   live        union of GET /api/placements/jobs/{jobId}/placed-students once
 *               per job (the corpus tops out at ~7 jobs for a single company).
 *   historical  ONE GET /api/placements/companies/{company}/placed-students —
 *               the 2025-26 snapshot has no live job postings to key a roster
 *               by, so it is addressed by company name and returns the same
 *               { job, placedCount, students } payload.
 *
 * A job that fails is reported as `partial` rather than failing the page: the
 * other jobs' students are still real and still worth showing. `error` is set
 * only when EVERY request failed, i.e. when there is genuinely nothing to render.
 */

export interface UseCompanyRosterState {
  students: PlacedStudent[];
  loading: boolean;
  /** Hard failure: every request failed, so no roster exists. */
  error: string | null;
  /** At least one request failed — the figures below are a subset. */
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

export function useCompanyRoster(jobIds: string[], company?: string): UseCompanyRosterState {
  const { season, isHistorical } = useSeason();
  const idsKey = keyOf(jobIds);
  const companyKey = (company ?? '').trim();
  const [state, setState] = useState<RosterState>(EMPTY);
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    // ---- Historical: one company-keyed read ---------------------------------
    if (isHistorical) {
      if (!companyKey) {
        setState(EMPTY);
        return () => controller.abort();
      }

      setState((prev) => ({ students: prev.students, loading: true, error: null, partial: false }));

      fetchCompanyRoster(companyKey, season, controller.signal).then(
        (result) => {
          if (controller.signal.aborted) return;
          setState({ students: result.students, loading: false, error: null, partial: false });
        },
        (caught: unknown) => {
          if (isAbortError(caught) || controller.signal.aborted) return;
          setState({
            students: [],
            loading: false,
            error: caught instanceof Error ? caught.message : 'Could not load the placed students for this company.',
            partial: false,
          });
        },
      );

      return () => controller.abort();
    }

    // ---- Live: union across the company's jobs ------------------------------
    if (!idsKey) {
      setState(EMPTY);
      return () => controller.abort();
    }

    setState((prev) => ({
      students: prev.students,
      loading: true,
      error: null,
      partial: false,
    }));

    const ids = idsKey.split('|').filter(Boolean);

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
          // Every request failed -> nothing was read, so this is a real error.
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
  }, [idsKey, companyKey, isHistorical, season, retryToken]);

  const reload = useCallback(() => setRetryToken((token) => token + 1), []);

  return { ...state, reload };
}
