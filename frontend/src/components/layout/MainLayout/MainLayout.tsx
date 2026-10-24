import { useCallback, useEffect, useRef, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { BrandMark } from '../../common/BrandMark/BrandMark';
import { Icon } from '../../common/Icon/Icon';
import { Footer } from '../Footer/Footer';
import { ClientSidebar } from '../ClientSidebar/ClientSidebar';
import { ChatWidget } from '../../chat/ChatWidget/ChatWidget';
import './MainLayout.scss';

/**
 * Client shell: left navigation rail + content column to its right.
 *
 * This shell is student-facing only — no admin link, no sync/script controls,
 * no API-host chip and no "ADMIN" badge. The admin console lives in its own
 * separate shell (`AdminShell`) with its own chrome.
 *
 * The rail is a full sidebar ≥860px, icon-only below that, and an off-canvas
 * drawer below 640px opened by the hamburger in the bar.
 *
 * There is deliberately NO section title in the bar any more. Every route
 * already states where you are — `PageHeader` / `page-head` print the `<h1>`
 * and its eyebrow, `JobHeader` carries its own "All Jobs" breadcrumb over a
 * company `<h1>`, and `NotFoundState` says "Page not found" — so the bar was
 * printing "Company-Wise Placement" directly above a heading that read
 * "Company-wise placement". Below 640px the rail is gone entirely, so the bar
 * reappears there carrying the menu button and the product mark instead: the
 * one thing the hidden drawer would otherwise take with it.
 */
export function MainLayout() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const closeDrawer = useCallback(() => setDrawerOpen(false), []);
  const menuRef = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);

  // Focus goes back where it came from. The drawer moves focus into itself
  // (ClientSidebar), so without this a closed drawer strands the reader on
  // <body> at the top of the document and the next Tab starts over.
  useEffect(() => {
    if (drawerOpen) {
      wasOpen.current = true;
      return;
    }
    if (!wasOpen.current) return;
    wasOpen.current = false;
    menuRef.current?.focus();
  }, [drawerOpen]);

  // The drawer is fixed over the page but only covers part of it, so a drag
  // on the visible strip would scroll the content underneath — the classic
  // "my menu closed itself while I was reading it" accident. Locking the
  // document while it is open costs one class and is undone on close; see
  // `body.is-nav-locked` in _utilities.scss for why it is not an inline
  // style (a dialog's `useDialogFocus` owns that value and restores it).
  useEffect(() => {
    if (!drawerOpen) return undefined;
    document.body.classList.add('is-nav-locked');
    return () => document.body.classList.remove('is-nav-locked');
  }, [drawerOpen]);

  return (
    <div className="client-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <ClientSidebar open={drawerOpen} onClose={closeDrawer} />
      {drawerOpen ? (
        <button type="button" className="client-shell__scrim" aria-label="Close navigation" onClick={closeDrawer} />
      ) : null}

      <div className="client-shell__body">
        <div className="client-shell__bar">
          <button
            ref={menuRef}
            type="button"
            className="client-shell__menu"
            aria-label="Open navigation"
            aria-expanded={drawerOpen}
            onClick={() => setDrawerOpen(true)}
          >
            <Icon name="menu" size={20} />
          </button>

          <span className="client-shell__brand">
            <BrandMark size="md" />
            <span className="client-shell__brand-name">JIIT Placement</span>
          </span>
        </div>

        <main id="main-content" className="app-main">
          <Outlet />
        </main>

        <Footer />

        {/* Fixed overlay chat launcher; present on every public page. */}
        <ChatWidget />
      </div>
    </div>
  );
}
