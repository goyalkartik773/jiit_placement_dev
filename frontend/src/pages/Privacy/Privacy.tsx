import { Link } from 'react-router-dom';
import { PageHeader } from '../../components/ui/PageHeader/PageHeader';
import { StaticPage, StaticPageSection } from '../../components/ui/StaticPage/StaticPage';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './Privacy.scss';

/**
 * Privacy policy — written from the code, not from a template.
 *
 * Every claim here was verified against the frontend source before it was
 * written, and each one is kept in sync with it:
 *   · `services/adminService.ts`  — admin session token + username live in
 *     SESSION storage (`jiit-admin-token` / `jiit-admin-username`), per-tab,
 *     sent only as an `Authorization: Bearer` header. No cookies.
 *   · `theme/ThemeProvider.tsx`   — `jiit-placement-theme` in local storage.
 *   · `season/SeasonProvider.tsx` — `jiit-placement-season` in local storage.
 *   · `season/SeasonAnnouncement.tsx` — `jiit-placement-announce-202526`
 *     (dismissal flag) in local storage.
 *   · `index.html`                — Google Analytics (GA4) tag and Google
 *     Fonts; no advertising scripts anywhere.
 *   · `services/apiClient.ts`     — no `credentials: 'include'`, no cookies.
 *
 * Update this page whenever any of those change.
 */
export function Privacy() {
  useDocumentTitle('Privacy Policy');
  return (
    <StaticPage>
      <PageHeader
        variant="report"
        eyebrow="Privacy"
        title="Privacy policy"
        summary="What this site stores, what it measures, and what it does not collect."
      />

      <StaticPageSection title="The short version">
        <p>
          The public pages do not require an account, ask for no personal details and set no forms
          that send us anything about you. The site stores a few display preferences in your own
          browser, and anonymous usage is measured with Google Analytics. There is no advertising on
          this site and no advertising cookies are set.
        </p>
      </StaticPageSection>

      <StaticPageSection title="What is collected from you">
        <p>
          <strong>Nothing directly.</strong> Browsing the dashboard, job listings, eligibility,
          analytics, placements, notices and student search needs no sign-in, and the site has no
          visitor-facing form that transmits personal data to us. We do not knowingly collect names,
          e-mail addresses, phone numbers or any other personal details from people who visit the
          public pages.
        </p>
        <p>
          Anonymous usage is measured with <strong>Google Analytics</strong> (Google Analytics 4),
          loaded from this site's own pages. Like most sites using it, that means Google collects
          standard usage data — which pages are viewed, roughly where from, and the browser/device
          type — using its own cookies (such as <code>_ga</code>). Google's own policies govern that
          data. The measurements are only used to understand which parts of the site are useful; they
          are never sold and never shared with advertisers, because there are none.
        </p>
      </StaticPageSection>

      <StaticPageSection title="Local storage on your device">
        <p>
          The site keeps a few preferences in your browser's local storage so it remembers them
          between visits. They never leave your device:
        </p>
        <ul className="static-page__list">
          <li>
            <strong>Theme</strong> (<code>jiit-placement-theme</code>) — your light/dark appearance
            choice.
          </li>
          <li>
            <strong>Season</strong> (<code>jiit-placement-season</code>) — which placement season
            you are currently viewing.
          </li>
          <li>
            <strong>Announcement dismissal</strong> (<code>jiit-placement-announce-202526</code>) —
            a flag recording that you closed the season notice, so it does not reappear.
          </li>
        </ul>
        <p>
          Clearing your browser's site data removes all of them at once; the site simply falls back
          to its defaults.
        </p>
      </StaticPageSection>

      <StaticPageSection title="Admin sign-in (site maintainers only)">
        <p>
          A separate admin console exists for the people who maintain the site. Signing in there
          stores an authentication token and the account name in your browser's{' '}
          <strong>session storage</strong> (<code>jiit-admin-token</code> and{' '}
          <code>jiit-admin-username</code>) so the session survives page reloads within that tab.
          It is per-tab and is cleared when the tab closes or the admin signs out, it is only ever
          sent back to the site's own admin API, and visitors to the public pages never use it. No
          visitor personal data is collected on those pages.
        </p>
      </StaticPageSection>

      <StaticPageSection title="Cookies and third parties">
        <p>
          The site's own code sets no cookies. Two third-party services are involved, both for
          making the site work rather than for advertising:
        </p>
        <ul className="static-page__list">
          <li>
            <strong>Google Analytics</strong> — anonymous usage measurement, as described above.
          </li>
          <li>
            <strong>Google Fonts</strong> — the site's web fonts are served from Google's font
            servers, so Google sees the request (including your IP address) when the page loads.
          </li>
        </ul>
        <p>
          There is no advertising network, no advertising cookie and no ad personalisation tag on
          this site. You can opt out of Google Analytics altogether with{' '}
          <a
            href="https://tools.google.com/dlpage/gaoptout"
            target="_blank"
            rel="noreferrer noopener"
          >
            Google's browser opt-out add-on
          </a>
          , and your browser's settings can block third-party storage generally.
        </p>
      </StaticPageSection>

      <StaticPageSection title="Placement information shown on the site">
        <p>
          The pages display placement information that is already shared publicly on campus: job
          postings, drive notices and offer details aggregated from campus recruiting
          communications. Depending on what a notice contained, that can include a student's name,
          enrolment number or e-mail alongside their offer. Nothing here is collected from site
          visitors, and none of it is verified or guaranteed to be accurate — the{' '}
          <Link to="/about">About</Link> page explains where it comes from and its limits.
        </p>
      </StaticPageSection>

      <StaticPageSection title="Changes and questions">
        <p>
          This policy describes what the site actually does today, and it will change if the site
          does. If something here looks wrong or outdated, please tell the maintainers — see the{' '}
          <Link to="/contact">Contact</Link> page.
        </p>
      </StaticPageSection>
    </StaticPage>
  );
}
