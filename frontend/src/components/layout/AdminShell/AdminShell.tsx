import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { API_BASE_URL } from '../../../services/apiClient';
import './AdminShell.scss';

function apiHostLabel(): string {
  try {
    return new URL(API_BASE_URL).host;
  } catch {
    return API_BASE_URL;
  }
}

interface AdminNavItem {
  /** Hash anchor on the console page (e.g. `#workers`). */
  href: string;
  label: string;
}

interface AdminRouteItem {
  /** A sibling admin screen — the one entry here that is a real route. */
  to: string;
  label: string;
}

const ADMIN_ROUTES: AdminRouteItem[] = [
  { to: '/admin/analytics', label: 'Analytics' },
  { to: '/admin/chat-logs', label: 'Chat Logs' },
];

/**
 * Admin-only navigation: sections of the console page plus the one sibling
 * admin screen (`Analytics`). No client route is exposed here — the client
 * shell never links back to `/admin` either.
 *
 * The hash entries are anchors while you are on `/admin`, and become
 * `/admin#…` links when you are on `/admin/analytics`, so "Services" from the
 * dashboard still lands on the console section instead of a dead anchor.
 */
const ADMIN_NAV: AdminNavItem[] = [
  { href: '#workers', label: 'Services' },
  { href: '#inventory', label: 'Inventory' },
  { href: '#activity', label: 'Activity' },
];

/**
 * Admin shell — deliberately its own thing.
 *
 * Technical/console language: monospace type, a dark chrome bar, uppercase
 * labels and a live API-host readout. It shares no component, colour or
 * typographic voice with the client shell, and it carries no friendly
 * dashboard navigation — an administrator gets the console and nothing else.
 */
export function AdminShell() {
  const { pathname } = useLocation();
  const onConsole = pathname === '/admin';

  return (
    <div className="admin-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <header className="admin-shell__bar">
        <div className="admin-shell__brand">
          <span className="admin-shell__mark" aria-hidden="true" />
          <span className="admin-shell__brand-name">JIIT Placement</span>
          <span className="admin-shell__slash" aria-hidden="true">
            /
          </span>
          <span className="admin-shell__console">admin console</span>
        </div>

        <nav className="admin-shell__nav" aria-label="Admin console sections">
          {ADMIN_ROUTES.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `admin-shell__nav-link${isActive ? ' is-active' : ''}`}
            >
              {item.label}
            </NavLink>
          ))}
          {ADMIN_NAV.map((item) => (
            <a
              key={item.href}
              className="admin-shell__nav-link"
              // On the console itself a plain hash keeps native anchor
              // scrolling; from the Analytics screen the same entry has to
              // cross routes first, so it carries the full path.
              href={onConsole ? item.href : `/admin${item.href}`}
            >
              {item.label}
            </a>
          ))}
        </nav>

        <span className="admin-shell__api" title={`Backend API base URL — ${API_BASE_URL}`}>
          <span className="admin-shell__api-dot" aria-hidden="true" />
          api · {apiHostLabel()}
        </span>
      </header>

      <main id="main-content" className="admin-shell__main">
        <Outlet />
      </main>
    </div>
  );
}
