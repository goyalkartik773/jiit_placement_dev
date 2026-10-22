import './SeasonTransition.scss';

/**
 * The "switch" feeling, made visible — a small centred LOADER MODAL.
 *
 * When the season changes, the whole app is about to refetch and repaint. A
 * good product marks that beat with a brief, centred modal — a scrim that
 * quietly blocks the page and a small card with a spinner and the TARGET
 * season's name — so the change reads as an intentional "loading the other
 * season" rather than a silent flicker. This is that modal.
 *
 * It is honest about what it is: it never claims to be a progress bar and
 * disappears on its own once the swap settles. `role="status"` +
 * `aria-live="polite"` announce the switch to screen readers without stealing
 * focus.
 */
export function SeasonTransition({
  active,
  label,
  isHistorical,
}: {
  active: boolean;
  label: string;
  isHistorical: boolean;
}) {
  const line = isHistorical
    ? 'Loading the archived 2025–26 season — read-only snapshot.'
    : 'Loading the live 2026–27 season — real-time feed.';

  return (
    <div
      className={['season-transition', active ? 'is-active' : ''].filter(Boolean).join(' ')}
      role="status"
      aria-live="polite"
      aria-hidden={!active}
    >
      <div className="season-transition__scrim" />
      <div className="season-transition__card">
        <span
          className={[
            'season-transition__ring',
            isHistorical ? 'is-archived' : 'is-live',
          ].join(' ')}
          aria-hidden="true"
        >
          <svg viewBox="0 0 44 44" className="season-transition__spin">
            <circle cx="22" cy="22" r="18" className="season-transition__track" />
            <circle cx="22" cy="22" r="18" className="season-transition__arc" />
          </svg>
        </span>
        <span className="season-transition__body">
          <span className="season-transition__title">Switching to {label}</span>
          <span className="season-transition__line">{line}</span>
        </span>
      </div>
    </div>
  );
}
