/**
 * The two season ids, in one place the SERVICE layer can import without pulling
 * in React (SeasonProvider re-exports these for the UI). Keeping them here
 * means `placementService` can decide "omit the param for live, so a live
 * request is byte-for-byte what it was before seasons existed" without a
 * circular or React-coupled import.
 */

export type SeasonId = '202627' | '202526';

/** The current live season — the default, served by the untouched live pipeline. */
export const LIVE_SEASON: SeasonId = '202627';

/** The archived season — served by the hist-backed functions. */
export const HISTORICAL_SEASON: SeasonId = '202526';
