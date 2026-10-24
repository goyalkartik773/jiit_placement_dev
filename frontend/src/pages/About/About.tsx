import { Link } from 'react-router-dom';
import { PageHeader } from '../../components/ui/PageHeader/PageHeader';
import { StaticPage, StaticPageSection } from '../../components/ui/StaticPage/StaticPage';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './About.scss';

/**
 * About — who runs this site and where the data comes from.
 *
 * No fetch, no state: the page exists to be honest about the site's
 * provenance (independent, student-run, not the official placement cell)
 * and its limits (aggregated from publicly shared notices, so it can be
 * incomplete or delayed). Every claim here mirrors what the app actually
 * does — see `App.tsx` for the route list this page describes.
 */
export function About() {
  useDocumentTitle('About');
  return (
    <StaticPage>
      <PageHeader
        variant="report"
        eyebrow="About"
        title="About this site"
        summary="An independent, student-run placement information portal for JIIT."
      />

      <StaticPageSection title="What this site is">
        <p>
          <strong>
            This is an independent, student-run portal. It is not the official JIIT placement cell
            website, and it is not affiliated with, endorsed by or operated by the university.
          </strong>{' '}
          It is a side project built by students to make campus placement information easier to find
          in one place, instead of scattered across mailbox threads and portal announcements.
        </p>
        <p>
          Everything here exists to help students spot opportunities faster — a job posting they
          would otherwise miss, the eligibility a role requires, or which companies have been hiring.
        </p>
      </StaticPageSection>

      <StaticPageSection title="Where the data comes from">
        <p>
          The site aggregates placement information that is already shared publicly on campus: job
          postings, drive notices and placement announcements circulated through campus recruiting
          communications (placement e-mails and the Superset job portal), along with the offer
          details those notices contain.
        </p>
        <p>
          That information is displayed as it was received. Nothing on this site is written or
          verified by the placement cell, and no company or recruiter has reviewed it.
        </p>
      </StaticPageSection>

      <StaticPageSection title="What this site does not promise">
        <div className="static-page__note">
          <p>
            <strong>No accuracy, completeness or timeliness is guaranteed.</strong> Notices can be
            parsed incorrectly, deadlines can pass without an update, and a listing can be withdrawn
            before it is removed here. Treat every figure, deadline and eligibility rule you read on
            this site as something to double-check against the official placement communications
            before you act on it.
          </p>
        </div>
        <p>
          If you spot something wrong, fixing it is the whole point of the site — see{' '}
          <Link to="/contact">Contact</Link> for what makes a useful report.
        </p>
      </StaticPageSection>

      <StaticPageSection title="What is stored on your device">
        <p>
          The site does not require an account and does not collect personal data from visitors. It
          keeps a couple of preferences (your theme and the placement season you are viewing) in your
          browser's local storage, and anonymous usage is measured with Google Analytics. The full
          detail is on the <Link to="/privacy">Privacy policy</Link> page.
        </p>
      </StaticPageSection>
    </StaticPage>
  );
}
