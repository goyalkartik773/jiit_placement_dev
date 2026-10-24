import type { CSSProperties } from 'react';
import './SeasonTransition.scss';

/**
 * The "switch" feeling, made visible — a crossfade/slide between the TWO
 * season cards, then the target's name and a progress bar.
 *
 * When the season changes, the whole app refetches and repaints. This overlay
 * marks that beat: the card of the season you LEFT sits behind, the card of
 * the season you are ENTERING slides over it, a small arrow points the way,
 * and a thin bar fills across the transition window (its duration is the
 * `durationMs` the provider sets — the SAME timer that hides this overlay, so
 * bar-end and overlay-end are always in sync).
 *
 * WHY EXPLICIT `is-live` / `is-archived` SKIN CLASSES: `data-season` on <html>
 * flips to the TARGET the instant the switch starts, so the overlay cannot
 * lean on the page's season tokens — each card names its own skin. The tag
 * wording is derived the same way: the LEFT card says what it was, the ENTERING
 * card says what it is becoming.
 *
 * PERF CONTRACT (desktop + phone — this is a full-screen layer that appears
 * on every switch, so it must cost nothing at rest and stay flat while it
 * runs):
 *   - every keyframe animates ONLY `transform` / `opacity` — nothing that
 *     triggers layout or paint of the page behind;
 *   - the scrim FROSTS the page (`backdrop-filter: blur`) so the refetch
 *     happening behind the beat is never readable. The blur is static for
 *     the whole window (it re-runs only when the page behind actually
 *     repaints, never per frame) and exists only while active — idle is
 *     `visibility: hidden`, which removes the layer and its backdrop pass
 *     entirely, so the steady-state cost is still zero. No ANCESTOR of the
 *     scrim fades `opacity` (an ancestor would form a backdrop root and
 *     blank the blur); each piece fades itself instead;
 *   - `will-change` is applied only while the overlay is actually active,
 *     then dropped;
 *   - the DOM is static (~3 dozen nodes), and when idle the layer is
 *     `visibility: hidden`, so it is never painted or hit-tested.
 *
 * The bar represents this fixed transition WINDOW, not network progress —
 * the text never claims data has finished loading, and the honest answer if
 * the data is slower is that the screens themselves show their own states.
 *
 * `role="status"` + `aria-live="polite"` announce the switch. The cards are a
 * decorative restatement of the title, so they are `aria-hidden`.
 */
export function SeasonTransition({
  active,
  label,
  fromLabel,
  isHistorical,
  durationMs,
}: {
  active: boolean;
  /** Target season, e.g. `2025–26`. */
  label: string;
  /** Season being left, e.g. `2026–27`. */
  fromLabel: string;
  /** True when the TARGET is the archive (drives which card is which). */
  isHistorical: boolean;
  /** Length of the transition window — one number for overlay + bar. */
  durationMs: number;
}) {
  // Left card: the season being left, skinned as itself. Right card: the
  // target, skinned as itself. Each skin is explicit, never inherited.
  const fromSkin = isHistorical ? 'is-live' : 'is-archived';
  const toSkin = isHistorical ? 'is-archived' : 'is-live';
  const fromTag = isHistorical ? 'Live Season' : 'Archived';
  const toTag = isHistorical ? 'Archived' : 'Live Season';

  const card = (which: string, skin: string, year: string, tag: string) => (
    <div
      className={[
        'season-transition__card',
        `season-transition__card--${which}`,
        skin,
      ].join(' ')}
    >
      <span className="season-transition__card-year">{year}</span>
      <span className="season-transition__card-tag">
        <span className="season-transition__card-dot" />
        {tag}
      </span>
      <span className="season-transition__bars">
        <span className="season-transition__bar" />
        <span className="season-transition__bar" />
        <span className="season-transition__bar" />
        <span className="season-transition__bar" />
        <span className="season-transition__bar" />
        <span className="season-transition__bar" />
      </span>
    </div>
  );

  return (
    <div
      className={['season-transition', active ? 'is-active' : ''].filter(Boolean).join(' ')}
      role="status"
      aria-live="polite"
      aria-hidden={!active}
      style={{ '--season-transition-ms': `${durationMs}ms` } as CSSProperties}
    >
      <div className="season-transition__scrim" />

      {/* ---- The two season cards + the arrow between them (decorative) ---- */}
      {/* Keyed by target label: switching BACK within the same beat never
          removes `is-active`, so the animations would not replay — remounting
          the stage on a real direction change restarts them cleanly. It is a
          ~25-node subtree; remount cost is a rounding error against the
          animation it guarantees. */}
      <div className="season-transition__stage" aria-hidden="true" key={label}>
        <div className="season-transition__cards">
          {card('from', fromSkin, fromLabel, fromTag)}

          {/* Curved arrow: source card -> target card, gold like the design. */}
          <svg className="season-transition__arrow" viewBox="0 0 48 38" fill="none">
            <path
              d="M4 6c16-6 32-2 36 14 1 5-1 10-4 14"
              stroke="currentColor"
              strokeWidth="3"
              strokeLinecap="round"
            />
            <path
              d="M28 30l8 4 3-9"
              stroke="currentColor"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>

          {card('to', toSkin, label, toTag)}
        </div>

        <span className="season-transition__copy">
          <span className="season-transition__title">Switching to {label}</span>
          <span className="season-transition__line">
            Updating statistics, companies and placement data…
          </span>
        </span>

        <span className="season-transition__track">
          <span className="season-transition__fill" />
        </span>
      </div>
    </div>
  );
}
