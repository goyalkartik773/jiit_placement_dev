import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ToastProvider } from './components/common/Toast/Toast';
import { AdminShell } from './components/layout/AdminShell/AdminShell';
import { MainLayout } from './components/layout/MainLayout/MainLayout';
import { ThemeProvider } from './theme/ThemeProvider';
import { Admin } from './pages/Admin/Admin';
import { Analytics } from './pages/Analytics/Analytics';
import { CompanyPlacement } from './pages/CompanyPlacement/CompanyPlacement';
import { Dashboard } from './pages/Dashboard/Dashboard';
import { EmailNotices } from './pages/EmailNotices/EmailNotices';
import { JobDetails } from './pages/JobDetails/JobDetails';
import { Jobs } from './pages/Jobs/Jobs';
import { NotFound } from './pages/NotFound/NotFound';
import { Placements } from './pages/Placements/Placements';
import { StudentSearch } from './pages/StudentSearch/StudentSearch';
import { SupersetNotices } from './pages/SupersetNotices/SupersetNotices';

/**
 * Route table — two separate shells, never one merged navigation:
 *
 *   admin shell (AdminShell — own chrome, admin-only nav)
 *     /admin            -> Admin console (sign-in + job sync)
 *
 *   client shell (MainLayout — left rail, student-facing)
 *     /                 -> Dashboard (client home)
 *     /analytics        -> Placement analytics (tabbed: branches / companies /
 *                          distribution / timeline)
 *     /jobs             -> Active Job Listing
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
    <ThemeProvider>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<AdminShell />}>
              <Route path="/admin" element={<Admin />} />
            </Route>
            <Route element={<MainLayout />}>
              <Route path="/" element={<Dashboard />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/jobs" element={<Jobs />} />
              <Route path="/jobs/:jobId" element={<JobDetails />} />
              <Route path="/placements" element={<Placements />} />
              <Route path="/placements/:company" element={<CompanyPlacement />} />
              <Route path="/students" element={<StudentSearch />} />
              <Route path="/email-notices" element={<EmailNotices />} />
              <Route path="/superset-notices" element={<SupersetNotices />} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </ThemeProvider>
  );
}
