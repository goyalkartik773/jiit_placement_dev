import './SeasonTransition.scss';

/**
 * The "switch" feeling, made visible.
 *
 * When the season changes, the whole app is about to refetch and repaint. A
 * good SaaS season/workspace switcher marks that beat with a light, physical
 * gesture so the change reads as intentional rather than as a flicker. This is
 * that gesture: a soft gradient band that sweeps once across the viewport and
 * fades — pointer-events-none, purely decorative, gone in half a second.
 *
 * It never blocks input and never claims to be a progress bar: it is the
 * visual handshake between "you pressed the switch" and "the data is now the
 * other season".
 */
export function SeasonTransition({ active }: { active: boolean }) {
  return (
    <div
      className={['season-transition', active ? 'is-active' : ''].filter(Boolean).join(' ')}
      aria-hidden="true"
    >
      <span className="season-transition__sweep" />
    </div>
  );
}
