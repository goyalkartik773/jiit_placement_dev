import { useEffect, useRef, useState } from 'react';
import { Icon, type IconName } from '../components/common/Icon/Icon';
import { HISTORICAL_SEASON, LIVE_SEASON, useSeason, type SeasonId } from './SeasonProvider';
import './SeasonSwitcher.scss';

 /**
 * 3D Briefcase and ID Badge SVG illustration for the Placement Season header.
 */
function PlacementIllustration() {
  return (
    <svg
      width="100"
      height="74"
      viewBox="0 0 100 74"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="season-switcher__illustration"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="briefcaseGrad" x1="30" y1="18" x2="90" y2="68" gradientUnits="userSpaceOnUse">
          <stop stopColor="#3b82f6" />
          <stop offset="1" stopColor="#1e3a8a" />
        </linearGradient>
        <linearGradient id="briefcaseFlap" x1="32" y1="20" x2="88" y2="44" gradientUnits="userSpaceOnUse">
          <stop stopColor="#60a5fa" />
          <stop offset="1" stopColor="#2563eb" />
        </linearGradient>
        <filter id="cardShadow" x="6" y="24" width="48" height="42" filterUnits="userSpaceOnUse" colorInterpolationFilters="sRGB">
          <feDropShadow dx="0" dy="4" stdDeviation="3.5" floodColor="#0f172a" floodOpacity="0.14" />
        </filter>
        <filter id="briefcaseShadow" x="26" y="12" width="70" height="58" filterUnits="userSpaceOnUse" colorInterpolationFilters="sRGB">
          <feDropShadow dx="0" dy="6" stdDeviation="4.5" floodColor="#1e293b" floodOpacity="0.16" />
        </filter>
      </defs>

      {/* Ambient Sparkles */}
      <path d="M18 11L19.3 15.7L24 17L19.3 18.3L18 23L16.7 18.3L12 17L16.7 15.7L18 11Z" fill="#93c5fd" opacity="0.85" />
      <path d="M84 7L85 11L89 12L85 13L84 17L83 13L79 12L83 11L84 7Z" fill="#93c5fd" opacity="0.75" />
      <path d="M92 27L92.8 29.8L95.6 30.6L92.8 31.4L92 34.2L91.2 31.4L88.4 30.6L91.2 29.8L92 27Z" fill="#bfdbfe" opacity="0.65" />

      {/* Briefcase */}
      <g filter="url(#briefcaseShadow)">
        {/* Handle */}
        <path d="M48 15C48 12.8 49.8 11 52 11H66C68.2 11 70 12.8 70 15V18H48V15Z" fill="#1e3a8a" />
        <path d="M51 15C51 14.4 51.4 14 52 14H66C66.6 14 67 14.4 67 15V18H51V15Z" fill="#e0e7ff" opacity="0.95" />

        {/* Main Body */}
        <rect x="32" y="18" width="58" height="44" rx="8" fill="url(#briefcaseGrad)" />

        {/* Front Flap */}
        <path d="M32 23C32 19.7 34.7 17 38 17H84C87.3 17 90 19.7 90 23V35C90 35 79 40 61 40C43 40 32 35 32 35V23Z" fill="url(#briefcaseFlap)" />

        {/* Clasp & Lock */}
        <rect x="57" y="32" width="8" height="9" rx="2" fill="#f8fafc" />
        <rect x="59" y="35" width="4" height="2" rx="1" fill="#64748b" />
      </g>

      {/* ID Badge Card */}
      <g filter="url(#cardShadow)">
        <rect x="12" y="27" width="36" height="28" rx="5" fill="#ffffff" stroke="#e2e8f0" strokeWidth="1" />
        {/* Lanyard slot */}
        <rect x="25" y="29.5" width="10" height="2.5" rx="1.2" fill="#cbd5e1" />
        {/* Avatar circle */}
        <circle cx="20" cy="41" r="4.5" fill="#60a5fa" />
        {/* Content bars */}
        <rect x="28" y="37.5" width="16" height="3" rx="1.5" fill="#94a3b8" />
        <rect x="28" y="43" width="11" height="2.5" rx="1" fill="#cbd5e1" />
      </g>
    </svg>
  );
}

const OPTIONS: ReadonlyArray<{
  value: SeasonId;
  year: string;
  status: string;
  icon: IconName;
  actionText: string;
  blurb: string;
}> = [
  {
    value: LIVE_SEASON,
    year: '2026-27',
    status: 'Live',
    icon: 'zap',
    actionText: 'View Details',
    blurb: 'Real-time feed — current offers, notices and eligibility.',
  },
  {
    value: HISTORICAL_SEASON,
    year: '2025-26',
    status: 'Archived',
    icon: 'archive',
    actionText: 'View Archive',
    blurb: 'Frozen snapshot of the 2025-26 batch. Read-only.',
  },
];

export function SeasonSwitcher() {
  const { season, setSeason } = useSeason();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const current = OPTIONS.find((option) => option.value === season) ?? OPTIONS[0];

  // Close on outside press / Escape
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

  // Focus management on open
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
      {/* ---- Trigger: Modern rounded pill matching design ---- */}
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
        <span className="season-switcher__trigger-icon-wrap" aria-hidden="true">
          <Icon name={current.icon} size={15} className="season-switcher__trigger-icon" />
        </span>
        <span className="season-switcher__trigger-text">
          <span className="season-switcher__trigger-year">{current.year}</span>
          <span className="season-switcher__trigger-status">
            <span className="season-switcher__trigger-dot" aria-hidden="true" />
            {current.status}
          </span>
        </span>
        <Icon name="chevron-down" size={14} className="season-switcher__chevron" />
      </button>

      {/* ---- Menu: Popover Card matching reference design ---- */}
      {open ? (
        <div
          ref={menuRef}
          className="season-switcher__menu"
          role="listbox"
          aria-label="Choose a placement season"
          onKeyDown={onMenuKeyDown}
        >
          {/* Header Banner with Title + 3D Illustration */}
          <div className="season-switcher__header">
            <div className="season-switcher__header-content">
              <div className="season-switcher__header-badge" aria-hidden="true">
                <Icon name="calendar" size={20} className="season-switcher__header-icon" />
              </div>
              <div className="season-switcher__header-text">
                <h3 className="season-switcher__title">Placement Season</h3>
                <p className="season-switcher__subtitle">Track the latest placement updates and offers</p>
              </div>
            </div>
            <PlacementIllustration />
          </div>

          {/* Cards for each season */}
          <div className="season-switcher__options">
            {OPTIONS.map((option) => {
              const active = option.value === season;
              const isHist = option.value === HISTORICAL_SEASON;
              return (
                <div
                  key={option.value}
                  role="menuitemradio"
                  aria-checked={active}
                  tabIndex={active ? 0 : -1}
                  className={[
                    'season-switcher__card',
                    isHist ? 'is-archived' : 'is-live',
                    active ? 'is-active' : '',
                  ]
                    .filter(Boolean)
                    .join(' ')}
                  onClick={() => choose(option.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      choose(option.value);
                    }
                  }}
                >
                  {/* Left Badge with Icon + Status Tag */}
                  <div className="season-switcher__card-badge" aria-hidden="true">
                    <Icon name={option.icon} size={20} className="season-switcher__card-icon" />
                    <span className="season-switcher__card-status">
                      {!isHist && <span className="season-switcher__card-dot" />}
                      {option.status}
                    </span>
                  </div>

                  {/* Vertical Separator Line */}
                  <div className="season-switcher__card-divider" aria-hidden="true" />

                  {/* Body Content */}
                  <div className="season-switcher__card-body">
                    <div className="season-switcher__card-title-row">
                      <span className="season-switcher__card-year">{option.year}</span>
                    </div>
                    <p className="season-switcher__card-blurb">{option.blurb}</p>
                  </div>

                  {/* Right Action Button Pill */}
                  <button
                    type="button"
                    tabIndex={-1}
                    className={[
                      'season-switcher__card-btn',
                      isHist ? 'is-archived' : 'is-live',
                    ].join(' ')}
                    onClick={(e) => {
                      e.stopPropagation();
                      choose(option.value);
                    }}
                  >
                    <span>{option.actionText}</span>
                    <Icon name="chevron-right" size={13} className="season-switcher__card-btn-icon" />
                  </button>
                </div>
              );
            })}
          </div>

          {/* Footer note */}
          <div className="season-switcher__footer">
            <Icon name="info" size={15} className="season-switcher__footer-icon" aria-hidden="true" />
            <span className="season-switcher__footer-text">Stay updated with the latest placement cycle</span>
          </div>
        </div>
      ) : null}
    </div>
  );
}
