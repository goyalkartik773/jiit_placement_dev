import { Icon } from '../components/common/Icon/Icon';
import { HISTORICAL_SEASON, LIVE_SEASON, useSeason, type SeasonId } from './SeasonProvider';
import './SeasonSwitcher.scss';

/**
 * Season selector — Live 2026–27 · Archived 2025–26.
 *
 * Placement follows the convention the appearance toggle set: it lives in the
 * navigation rail's settings shelf, out of the content flow, because the season
 * is a lens the reader looks *through*, not a destination they navigate *to*.
 *
 * It is a two-option radiogroup with a sliding pill — the shape every good
 * SaaS season / workspace switcher uses — so the state is legible at a glance
 * and the act of switching is a small, satisfying gesture rather than a silent
 * dropdown pick. Arrow keys move within it (ARIA roving tabindex); the pill
 * rides a transform so it runs on the compositor.
 */

const OPTIONS: ReadonlyArray<{
  value: SeasonId;
  year: string;
  status: string;
  icon: 'zap' | 'archive';
}> = [
  { value: LIVE_SEASON, year: '2026–27', status: 'Live', icon: 'zap' },
  { value: HISTORICAL_SEASON, year: '2025–26', status: 'Archived', icon: 'archive' },
];

export function SeasonSwitcher() {
  const { season, setSeason } = useSeason();
  const activeIndex = Math.max(0, OPTIONS.findIndex((option) => option.value === season));

  return (
    <div className="season-switcher">
      <p className="season-switcher__label" id="season-switcher-label">
        <Icon name="calendar" size={12} />
        <span>Season</span>
      </p>

      <div
        className="season-switcher__group"
        role="radiogroup"
        aria-labelledby="season-switcher-label"
        // The pill's horizontal position is driven by the active index; the
        // CSS transition turns that into the slide.
        style={{ ['--season-index' as string]: activeIndex }}
      >
        <span className="season-switcher__pill" aria-hidden="true" />

        {OPTIONS.map((option, index) => {
          const active = option.value === season;
          return (
            <button
              key={option.value}
              type="button"
              role="radio"
              aria-checked={active}
              className={['season-switcher__option', active ? 'is-active' : ''].filter(Boolean).join(' ')}
              // `tabindex` roving: a radiogroup is ONE tab stop, arrows move
              // within it — what the ARIA pattern requires and what a keyboard
              // user expects from a segmented control.
              tabIndex={active ? 0 : -1}
              title={option.status === 'Live' ? 'Current placement season' : 'Archived season (read-only)'}
              onClick={() => setSeason(option.value)}
              onKeyDown={(event) => {
                if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft' && event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
                event.preventDefault();
                const delta = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : -1;
                const nextIndex = (index + delta + OPTIONS.length) % OPTIONS.length;
                setSeason(OPTIONS[nextIndex].value);
                const group = event.currentTarget.parentElement;
                const buttons = group?.querySelectorAll<HTMLButtonElement>('[role="radio"]');
                buttons?.[nextIndex]?.focus();
              }}
            >
              <Icon name={option.icon} size={14} className="season-switcher__icon" />
              <span className="season-switcher__text">
                <span className="season-switcher__year">{option.year}</span>
                <span className="season-switcher__status">{option.status}</span>
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
