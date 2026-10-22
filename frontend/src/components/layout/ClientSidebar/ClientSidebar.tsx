import { useEffect, useRef } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { BrandMark } from '../../common/BrandMark/BrandMark';
import { Icon, type IconName } from '../../common/Icon/Icon';
import { useSeason } from '../../../season/SeasonProvider';
import { ThemeToggle } from '../../../theme/ThemeToggle';
import './ClientSidebar.scss';

interface NavItem {
  to: string;
  label: string;
  /** Archive-season label — used instead of `label` when the reader is in 2025–26 (e.g. no job is "active" in a frozen snapshot). */
  labelHistorical?: string;
  icon: IconName;
  /** Exact-match routes (a prefix match would light up two items). */
  end?: boolean;
}

interface NavGroup {
  label: string;
  items: NavItem[];
}

/**
 * Client navigation, in product order, grouped by what the reader is doing
 * with it: reading the market (Overview), acting on openings (Opportunities),
 * looking a person up (People), reacting to what landed in the mailbox
 * (Signals).
 *
 * The groups are presentational — every route, label and icon is unchanged,
 * and each group owns a labelled nested list so assistive tech announces
 * "Signals, list, 2 items" before the item itself.
 */
const NAV_GROUPS: NavGroup[] = [
  {
    label: 'Overview',
    items: [
      { to: '/', label: 'Dashboard', icon: 'home', end: true },
      { to: '/analytics', label: 'Analytics', icon: 'chart', end: true },
    ],
  },
  {
    label: 'Opportunities',
    items: [
      { to: '/jobs', label: 'Active Job Listing', labelHistorical: 'Job Listings', icon: 'briefcase' },
      { to: '/eligibility', label: 'CGPA Eligibility', icon: 'checklist' },
      { to: '/placements', label: 'Company-Wise Placement', icon: 'building' },
    ],
  },
  {
    label: 'People',
    items: [
      { to: '/students', label: 'Student Search', icon: 'users', end: true },
    ],
  },
  {
    label: 'Signals',
    items: [
      { to: '/email-notices', label: 'Email Notices', icon: 'inbox' },
      { to: '/superset-notices', label: 'Superset Notices', icon: 'bell' },
    ],
  },
];

interface ClientSidebarProps {
  /** Drawer state — only meaningful below the drawer breakpoint. */
  open: boolean;
  onClose: () => void;
}

/**
 * Left navigation rail of the client shell.
 *
 * Layout by viewport:
 *   ≥860px     full rail — product mark, labelled groups
 *   640–859px  icon-only rail (labels collapse, `title` keeps the meaning)
 *   <640px     off-canvas drawer opened by the hamburger in the bar
 *
 * Active state is the accent treatment: soft accent background, accent text
 * and a 3px accent bar on the item's left edge. `NavLink` also writes
 * `aria-current="page"`, so the state is never colour-only.
 */
export function ClientSidebar({ open, onClose }: ClientSidebarProps) {
  const { pathname } = useLocation();
  const { label: seasonLabel, isHistorical } = useSeason();
  const navRef = useRef<HTMLElement>(null);

  // A drawer must never outlive the navigation that opened it.
  useEffect(() => onClose(), [pathname, onClose]);

  // Focus follows the drawer, not the button behind the scrim. Leaving focus
  // on the trigger means a screen reader keeps announcing "Open navigation,
  // expanded" while the reader is looking at the links, and Tab walks the
  // page that is supposed to be modal. The container takes the focus (it is
  // `tabIndex={-1}`, so it is announced as a region and is not itself a stop)
  // rather than the first link, which would be mistaken for "the current
  // page" on every single open.
  //
  // Two frames, not one: the drawer's closed state is `visibility: hidden`
  // and the open class only *starts* the transition that reveals it, so a
  // focus() issued in the same tick as the commit lands on an element the
  // browser still considers hidden — and a hidden element silently refuses
  // focus, with no error to say so. Two frames is ~32ms; a focus that never
  // arrives is the thing worth waiting for.
  useEffect(() => {
    if (!open) return undefined;
    let inner = 0;
    const outer = requestAnimationFrame(() => {
      inner = requestAnimationFrame(() => navRef.current?.focus());
    });
    return () => {
      cancelAnimationFrame(outer);
      cancelAnimationFrame(inner);
    };
  }, [open]);

  // Modal means modal: the scrim already blocks the pointer, so Tab is the
  // only way a reader gets behind it. This keeps the cycle inside the drawer
  // (shift+Tab from the first stop wraps to the last) and pulls focus back if
  // something outside stole it, without making the drawer's own container a
  // tab stop.
  useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
        return;
      }
      if (event.key !== 'Tab') return;
      const root = navRef.current;
      if (!root) return;
      const stops = Array.from(
        root.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), select:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'),
      ).filter((el) => el.getClientRects().length > 0);
      if (stops.length === 0) {
        event.preventDefault();
        return;
      }
      const first = stops[0];
      const last = stops[stops.length - 1];
      const active = document.activeElement as HTMLElement | null;
      const inside = !!active && root.contains(active);
      if (event.shiftKey) {
        if (!inside || active === first || active === root) {
          event.preventDefault();
          last.focus();
        }
      } else if (!inside || active === last) {
        event.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  return (
    <nav
      ref={navRef}
      tabIndex={-1}
      className={['client-nav', open ? 'is-open' : ''].filter(Boolean).join(' ')}
      aria-label="Primary"
    >
      <div className="client-nav__brand">
        <BrandMark />
        <span className="client-nav__brand-text">
          <span className="client-nav__brand-name">JIIT Placement</span>
          <span className="client-nav__brand-sub">Beyond the Official</span>
        </span>
        <button type="button" className="client-nav__close" onClick={onClose} aria-label="Close navigation">
          <Icon name="x" size={18} />
        </button>
      </div>

      <div className="client-nav__groups">
        {/* The "Signals" group (Email + Superset notices) is a LIVE-only view:
            the archived 2025–26 snapshot has no mailbox or Superset feed behind
            it, so rather than two dead links the whole group is omitted. */}
        {NAV_GROUPS.filter((group) => !(isHistorical && group.label === 'Signals')).map((group) => {
          const labelId = `nav-group-${group.label.toLowerCase().replace(/\s+/g, '-')}`;
          return (
            <div className="client-nav__group" key={group.label}>
              <p className="client-nav__group-label" id={labelId}>
                {group.label}
              </p>
              <ul className="client-nav__list" aria-labelledby={labelId}>
                {group.items.map((item) => (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.end}
                      title={isHistorical && item.labelHistorical ? item.labelHistorical : item.label}
                      className={({ isActive }) =>
                        ['client-nav__item', isActive ? 'is-active' : ''].filter(Boolean).join(' ')
                      }
                    >
                      <Icon name={item.icon} size={17} className="client-nav__icon" />
                      <span className="client-nav__label">
                        {isHistorical && item.labelHistorical ? item.labelHistorical : item.label}
                      </span>
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>

      {/* Footer = the settings shelf: appearance first, session note last. The
          season switch moved to the top-right of the shell (SeasonDock) — a
          season/workspace switch needs to be visible on every screen, not
          buried at the end of the rail. */}
      <div className="client-nav__foot">
        <ThemeToggle />
        <p className="client-nav__session">Placement cell · session {seasonLabel}</p>
      </div>
    </nav>
  );
}
