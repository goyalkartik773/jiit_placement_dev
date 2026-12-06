import { lazy, Suspense } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ErrorBoundary } from './components/common/ErrorBoundary/ErrorBoundary';
import { ToastProvider } from './components/common/Toast/Toast';
import { AdminShell } from './components/layout/AdminShell/AdminShell';
import { MainLayout } from './components/layout/MainLayout/MainLayout';
import { LiveSeasonOnly } from './season/LiveSeasonOnly';
import { SeasonProvider } from './season/SeasonProvider';
import { ThemeProvider } from './theme/ThemeProvider';
import { Admin } from './pages/Admin/Admin';
import { AdminAnalytics } from './pages/Admin/AdminAnalytics';
import { AdminChatLogs } from './pages/Admin/AdminChatLogs';
import { Analytics } from './pages/Analytics/Analytics';
import { CompanyPlacement } from './pages/CompanyPlacement/CompanyPlacement';
import { Dashboard } from './pages/Dashboard/Dashboard';
import { EmailNotices } from './pages/EmailNotices/EmailNotices';
import { Eligibility } from './pages/Eligibility/Eligibility';
import { JobDetails } from './pages/JobDetails/JobDetails';
import { Jobs } from './pages/Jobs/Jobs';
import { NotFound } from './pages/NotFound/NotFound';
import { Placements } from './pages/Placements/Placements';
import { StudentSearch } from './pages/StudentSearch/StudentSearch';
import { SupersetNotices } from './pages/SupersetNotices/SupersetNotices';

// The three information pages and the catch-all's neighbours are pure copy:
// nothing else imports them, and they are not on the first paint of any data
// screen, so they are split out of the main chunk.
const About = lazy(() => import('./pages/About/About').then((m) => ({ default: m.About })));
const Contact = lazy(() => import('./pages/Contact/Contact').then((m) => ({ default: m.Contact })));
const Privacy = lazy(() => import('./pages/Privacy/Privacy').then((m) => ({ default: m.Privacy })));

/**
 * Route table — two separate shells, never one merged navigation:
 *
 *   admin shell (AdminShell — own chrome, admin-only nav)
 *     /admin            -> Admin console (sign-in + job sync)
 *     /admin/analytics  -> Google Analytics 4 usage dashboard. Deliberately
 *                          NOT a child route of /admin and NOT the public
 *                          /analytics placement screen — separate shell,
 *                          separate [Authorize] API, separate purpose.
 *
 *   client shell (MainLayout — left rail, student-facing)
 *     /                 -> Dashboard (client home)
 *     /analytics        -> Placement analytics (tabbed: branches / companies /
 *                          distribution / timeline)
 *     /jobs             -> Active Job Listing
 *     /eligibility      -> CGPA Eligibility Dashboard (server-computed verdicts)
 *     /placements       -> Company-wise placement summary (the company list)
 *     /placements/:company -> One company's placement intelligence screen
 *                              (keyed by the display name `row.company`, so a
 *                              link built from a row always resolves back to
 *                              that same row)
 *     /students         -> Student directory: search by name, enrolment
 *                          number or email and get every company the person
 *                          holds an offer from
 *     /email-notices    -> Notices parsed from the placement emails
 *     /superset-notices -> Notices synced from the Superset portal
 *     /jobs/:jobId      -> Job details
 *     *                 -> NotFound
 *
 * An unmatched /admin/* path falls through to the client catch-all rather
 * than exposing the console chrome to a route that does not exist.
 */
export default function App() {
  return (
    // ThemeProvider is the OUTERMOST consumer-facing provider: the toast
    // layer and both shells render inside it, so a toast or a dialog raised
    // from either shell still resolves `data-theme` from <html> and never
    // outlives the theme. It owns no routing and no fetches.
    //
    // SeasonProvider sits INSIDE BrowserRouter (but wrapping Routes) because
    // the top-right SeasonDock reads the route to hide itself on the admin
    // console — everything inside Routes can still `useSeason`.
    <ThemeProvider>
      <ToastProvider>
        <BrowserRouter>
          <SeasonProvider>
            {/* The boundary wraps the ROUTED content (both shells included):
                a render crash anywhere below it replaces the blank tab with
                the fallback's reload / go-home card instead. */}
            <ErrorBoundary>
              <Suspense fallback={null}>
                <Routes>
                  <Route element={<AdminShell />}>
                    <Route path="/admin" element={<Admin />} />
                    {/* The console's one sibling screen. Same shell, same JWT gate —
                        the page renders the admin sign-in itself, and every
                        `/api/admin/analytics/*` call is [Authorize] server-side. */}
                    <Route path="/admin/analytics" element={<AdminAnalytics />} />
                    <Route path="/admin/chat-logs" element={<AdminChatLogs />} />
                  </Route>
                  <Route element={<MainLayout />}>
                    <Route path="/" element={<Dashboard />} />
                    <Route path="/analytics" element={<Analytics />} />
                    <Route path="/jobs" element={<Jobs />} />
                    <Route path="/eligibility" element={<Eligibility />} />
                    <Route path="/jobs/:jobId" element={<JobDetails />} />
                    <Route path="/placements" element={<Placements />} />
                    <Route path="/placements/:company" element={<CompanyPlacement />} />
                    <Route path="/students" element={<StudentSearch />} />
                    {/* Live-only: the archived 2025–26 snapshot has no mailbox or
                        Superset feed behind it, so these are omitted from the
                        archive — the nav hides them and a direct URL redirects. */}
                    <Route
                      path="/email-notices"
                      element={<LiveSeasonOnly><EmailNotices /></LiveSeasonOnly>}
                    />
                    <Route
                      path="/superset-notices"
                      element={<LiveSeasonOnly><SupersetNotices /></LiveSeasonOnly>}
                    />
                    {/* Information pages — static copy, lazy-loaded. */}
                    <Route path="/about" element={<About />} />
                    <Route path="/contact" element={<Contact />} />
                    <Route path="/privacy" element={<Privacy />} />
                    <Route path="*" element={<NotFound />} />
                  </Route>
                </Routes>
              </Suspense>
            </ErrorBoundary>
          </SeasonProvider>
        </BrowserRouter>
      </ToastProvider>
    </ThemeProvider>
  );
}
