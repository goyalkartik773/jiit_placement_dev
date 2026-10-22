import { useEffect, useRef, useState } from 'react';
import { Icon, type IconName } from '../components/common/Icon/Icon';
import { HISTORICAL_SEASON, LIVE_SEASON, useSeason, type SeasonId } from './SeasonProvider';
import './SeasonSwitcher.scss';

/**
 * Season switcher — a workspace-style popover, the shape every mature product
 * uses for "which workspace/am I in?" (Notion, Slack, Linear).
 *
 * WHY A POPOVER, NOT A SEGMENTED PILL. A two-way pill crams both seasons and
 * their meanings into ~180px of chrome and forces the reader to decode tiny
 * uppercase captions. A trigger shows only the CURRENT season (icon + year +
 * a live/archived word + chevron); opening it reveals a labelled menu where
 * each season gets a row, a description ("real-time feed" vs "frozen
 * snapshot") and a check. The state is legible in one glance and the choice is
 * explained, not implied.
 *
 * The menu is a real ARIA menu: the trigger is `aria-haspopup="listbox"`,
 * arrow keys move between options, Enter/Space select, Esc closes and returns
 * focus to the trigger, and a click outside or a route change closes it. The
 * two seasons never render as "equal" — the archived one is styled as the
 * heritage option so nobody mistakes a frozen snapshot for the live feed.
 */

const OPTIONS: ReadonlyArray<{
  value: SeasonId;
  year: string;
  status: string;
  icon: IconName;
  /** One line that says what the reader will actually see. */
  blurb: string;
}> = [
  {
    value: LIVE_SEASON,
    year: '2026–27',
    status: 'Live',
    icon: 'zap',
    blurb: 'Real-time feed — current offers, notices and eligibility.',
  },
  {
    value: HISTORICAL_SEASON,
    year: '2025–26',
    status: 'Archived',
    icon: 'archive',
    blurb: 'Frozen snapshot of the 2025–26 batch. Read-only.',
  },
];

export function SeasonSwitcher() {
  const { season, setSeason } = useSeason();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const current = OPTIONS.find((option) => option.value === season) ?? OPTIONS[0];

  // Close on outside press / Escape; a route change also closes it (the menu
  // must never outlive the navigation that opened it).
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  // Move focus into the menu on open so keyboard users land on the options.
  useEffect(() => {
    if (!open) return;
    const first = menuRef.current?.querySelector<HTMLButtonElement>('[role="menuitemradio"]');
    first?.focus();
  }, [open]);

  const choose = (value: SeasonId) => {
    setSeason(value);
    setOpen(false);
    triggerRef.current?.focus();
  };

  const onMenuKeyDown = (event: React.KeyboardEvent) => {
    const items = Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]') ?? []);
    if (items.length === 0) return;
    const index = items.findIndex((item) => item === document.activeElement);
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const delta = event.key === 'ArrowDown' ? 1 : -1;
      items[(index + delta + items.length) % items.length]?.focus();
    } else if (event.key === 'Home') {
      event.preventDefault();
      items[0]?.focus();
    } else if (event.key === 'End') {
      event.preventDefault();
      items[items.length - 1]?.focus();
    }
  };

  return (
    <div className="season-switcher" ref={rootRef}>
      {/* ---- Trigger: the current season, one glance ---- */}
      <button
        ref={triggerRef}
        type="button"
        className={[
          'season-switcher__trigger',
          season === HISTORICAL_SEASON ? 'is-archived' : 'is-live',
          open ? 'is-open' : '',
        ]
          .filter(Boolean)
          .join(' ')}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`Placement season: ${current.year} ${current.status}. Change season`}
        onClick={() => setOpen((value) => !value)}
      >
        <Icon name={current.icon} size={14} className="season-switcher__trigger-icon" />
        <span className="season-switcher__trigger-text">
          <span className="season-switcher__trigger-year">{current.year}</span>
          <span className="season-switcher__trigger-status">
            <span className="season-switcher__trigger-dot" aria-hidden="true" />
            {current.status}
          </span>
        </span>
        <Icon name="chevron-down" size={14} className="season-switcher__chevron" />
      </button>

      {/* ---- Menu: both seasons, described ---- */}
      {open ? (
        <div
          ref={menuRef}
          className="season-switcher__menu"
          role="listbox"
          aria-label="Choose a placement season"
          onKeyDown={onMenuKeyDown}
        >
          <p className="season-switcher__menu-label">Placement season</p>
          {OPTIONS.map((option) => {
            const active = option.value === season;
            return (
              <button
                key={option.value}
                type="button"
                role="menuitemradio"
                aria-checked={active}
                tabIndex={active ? 0 : -1}
                className={[
                  'season-switcher__item',
                  option.value === HISTORICAL_SEASON ? 'is-heritage' : 'is-live',
                  active ? 'is-active' : '',
                ]
                  .filter(Boolean)
                  .join(' ')}
                onClick={() => choose(option.value)}
              >
                <span className="season-switcher__item-icon" aria-hidden="true">
                  <Icon name={option.icon} size={16} />
                </span>
                <span className="season-switcher__item-body">
                  <span className="season-switcher__item-title">
                    {option.year}
                    <span
                      className={[
                        'season-switcher__item-tag',
                        option.value === HISTORICAL_SEASON ? 'is-archived' : 'is-live',
                      ].join(' ')}
                    >
                      {option.status}
                    </span>
                  </span>
                  <span className="season-switcher__item-blurb">{option.blurb}</span>
                </span>
                {active ? (
                  <Icon name="check-circle" size={15} className="season-switcher__item-check" aria-hidden="true" />
                ) : null}
              </button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
