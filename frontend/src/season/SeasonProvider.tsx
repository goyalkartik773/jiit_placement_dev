import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { getJson, ApiError } from '../services/apiClient';
import { HISTORICAL_SEASON, LIVE_SEASON, type SeasonId } from './seasonConstants';
import { SeasonDock } from './SeasonDock';
import { SeasonTransition } from './SeasonTransition';
import { SeasonGuard } from './SeasonGuard';
import { SeasonAnnouncement } from './SeasonAnnouncement';

export { HISTORICAL_SEASON, LIVE_SEASON, type SeasonId };

/**
 * The two placement seasons, chosen globally and read by every placement
 * hook/service. `202627` (live) is the default and is served by the untouched
 * live pipeline; `202526` (archived) is served by the hist-backed functions.
 *
 * Three decisions live here and nowhere else:
 *
 *   1. LIVE IS THE DEFAULT. A first-time visitor — and anyone with a stale or
 *      corrupt store — lands on the live season, never the archive.
 *
 *   2. THE ATTRIBUTE IS ON <html>. `data-season="live|historical"` is what
 *      `_season.scss` keys off to give the archived season its own skin, so one
 *      attribute swap restyles every screen — components never read this
 *      context to decide their own colours.
 *
 *   3. SWITCHING IS A VISIBLE TRANSITION, not a silent refetch. `switching` is
 *      true for a beat after a change so the switcher and the content can play
 *      a short sweep — the user asked for the "impressive feel" a good SaaS
 *      season/workspace switcher gives.
 */

export const SEASON_STORAGE_KEY = 'jiit-placement-season';

/** How long the switch is treated as "in motion" for the loader modal. */
export const SEASON_TRANSITION_MS = 820;

const LABELS: { [key in SeasonId]: { label: string; tag: string } } = {
  '202627': { label: '2026–27', tag: 'Live' },
  '202526': { label: '2025–26', tag: 'Archived' },
};

function isSeason(value: unknown): value is SeasonId {
  return value === LIVE_SEASON || value === HISTORICAL_SEASON;
}

/** Never throws — a corrupt or unavailable store falls back to the live season. */
function readStoredSeason(): SeasonId {
  try {
    const raw = window.localStorage.getItem(SEASON_STORAGE_KEY);
    return isSeason(raw) ? raw : LIVE_SEASON;
  } catch {
    return LIVE_SEASON;
  }
}

/** Apply the season to the document. Idempotent. */
function applySeason(season: SeasonId): void {
  document.documentElement.dataset.season = season === HISTORICAL_SEASON ? 'historical' : 'live';
}

interface SeasonContextValue {
  /** The active season id — what every placement fetch is scoped to. */
  season: SeasonId;
  isHistorical: boolean;
  isLive: boolean;
  /** Human label: `2026–27` | `2025–26`. */
  label: string;
  /** Status word: `Live` | `Archived`. */
  tag: string;
  /** True for a beat after a change — drives the transition overlay. */
  switching: boolean;
  setSeason: (season: SeasonId) => void;
  /** Flip live ⇄ archive. */
  toggle: () => void;
}

const SeasonContext = createContext<SeasonContextValue | null>(null);

export function SeasonProvider({ children }: { children: ReactNode }) {
  const [season, setSeasonState] = useState<SeasonId>(readStoredSeason);
  const [switching, setSwitching] = useState(false);
  // True when the backend looks too old to serve the archive (the hist
  // endpoints 404). See the probe below — it is what turns "why are there
  // errors / live data in the archive?" into a clear, named explanation.
  const [archiveApiMissing, setArchiveApiMissing] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const probing = useRef(false);

  // Season → document (+ persist).
  useEffect(() => {
    applySeason(season);
    try {
      window.localStorage.setItem(SEASON_STORAGE_KEY, season);
    } catch {
      // Private mode / quota — the season still applies for this session.
    }
  }, [season]);

  // Capability probe: the ONLY historical-only endpoint is
  // /api/placements/hist/overview. If it 404s, the running backend predates
  // the season work, so the archived screens will 404 or silently show live
  // data. We flag it once per entry into the archive so the UI can SAY so,
  // instead of leaving the reader staring at unexplained errors.
  useEffect(() => {
    if (season !== HISTORICAL_SEASON || probing.current) return;
    let cancelled = false;
    probing.current = true;
    getJson(`/api/placements/hist/overview?season=${encodeURIComponent(HISTORICAL_SEASON)}`)
      .then(() => {
        if (!cancelled) setArchiveApiMissing(false);
      })
      .catch((error: unknown) => {
        // A hard 404 means "no such endpoint" — an old build. Network hiccups
        // are left alone; the screens surface those themselves.
        if (!cancelled && error instanceof ApiError && error.httpStatus === 404) {
          setArchiveApiMissing(true);
        }
      })
      .finally(() => {
        probing.current = false;
      });
    return () => {
      cancelled = true;
    };
  }, [season]);

  // Clear any pending switch timer on unmount.
  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
  }, []);

  const setSeason = useCallback((next: SeasonId) => {
    if (!isSeason(next)) return;
    setSeasonState((current) => {
      if (current === next) return current;
      // Start (or restart) the "switching" beat only on a real change.
      setSwitching(true);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setSwitching(false), SEASON_TRANSITION_MS);
      return next;
    });
  }, []);

  const toggle = useCallback(() => {
    setSeasonState((current) => {
      const next: SeasonId = current === LIVE_SEASON ? HISTORICAL_SEASON : LIVE_SEASON;
      setSwitching(true);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setSwitching(false), SEASON_TRANSITION_MS);
      return next;
    });
  }, []);

  const value = useMemo<SeasonContextValue>(() => {
    const meta = LABELS[season];
    return {
      season,
      isHistorical: season === HISTORICAL_SEASON,
      isLive: season === LIVE_SEASON,
      label: meta.label,
      tag: meta.tag,
      switching,
      setSeason,
      toggle,
    };
  }, [season, switching, setSeason, toggle]);

  const isHistorical = season === HISTORICAL_SEASON;
  const label = LABELS[season].label;
  // A switch always moves between the two seasons, so the card being LEFT is
  // simply the other one — no extra state needed for the crossfade's source.
  const fromLabel = LABELS[season === LIVE_SEASON ? HISTORICAL_SEASON : LIVE_SEASON].label;

  return (
    <SeasonContext.Provider value={value}>
      {children}
      {/* The top-right dock, the switch loader, the archive ribbon and the
          backend guard all render here so the whole app gets them from one
          place. SeasonDock reads the route to hide itself on the admin
          console, so this provider MUST sit inside <BrowserRouter> (see
          App.tsx). */}
      <SeasonDock />
      <SeasonAnnouncement />
      <SeasonTransition
        active={switching}
        label={label}
        fromLabel={fromLabel}
        isHistorical={isHistorical}
        durationMs={SEASON_TRANSITION_MS}
      />
      {isHistorical ? <div className="season-ribbon" aria-hidden="true" /> : null}
      <SeasonGuard
        visible={isHistorical && archiveApiMissing}
        onSwitchToLive={() => setSeason(LIVE_SEASON)}
      />
    </SeasonContext.Provider>
  );
}

export function useSeason(): SeasonContextValue {
  const context = useContext(SeasonContext);
  if (!context) throw new Error('useSeason must be used inside <SeasonProvider>');
  return context;
}

/**
 * The `PageHeader` eyebrow for the current season ("Placement Cell · Session
 * 2026–27" live, "…2025–26" archived). Replaces the hardcoded `SESSION_EYEBROW`
 * const so a header can never announce the wrong session after a switch.
 */
export function useSessionEyebrow(): string {
  const { label } = useSeason();
  return `Placement Cell · Session ${label}`;
}
