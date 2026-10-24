import { PageHeader } from '../../components/ui/PageHeader/PageHeader';
import { StaticPage, StaticPageSection } from '../../components/ui/StaticPage/StaticPage';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './Contact.scss';

/**
 * Contact — how to report wrong or stale data.
 *
 * Deliberately static: the site publishes no contact address (none exists in
 * this codebase to link to), so the page does not invent one and ships no
 * form that would silently do nothing. It states what a useful report
 * contains and where to take it.
 */
export function Contact() {
  useDocumentTitle('Contact');
  return (
    <StaticPage>
      <PageHeader
        variant="report"
        eyebrow="Contact"
        title="Contact &amp; reports"
        summary="Found something wrong? Reports from students are what keep this site accurate."
      />

      <StaticPageSection title="Report incorrect or outdated information">
        <p>
          This site is run by students and its data is parsed automatically, so it will sometimes be
          wrong. If you spot a mistake, please raise it with the site maintainers — the students who
          built and run this portal — through the channels you already use to reach them (your batch
          or branch representatives, or the maintainers directly).
        </p>
        <div className="static-page__note">
          <p>
            <strong>No public contact address is published here.</strong> Rather than list an inbox
            that may go unread, this page asks you to report through the student channels that
            already exist on campus. If you are reading a listing and something on it looks wrong,
            the fastest check is always the official placement communications.
          </p>
        </div>
      </StaticPageSection>

      <StaticPageSection title="What makes a useful report">
        <p>The reports that get fixed fastest are the specific ones. Especially useful:</p>
        <ul className="static-page__list">
          <li>
            <strong>Wrong figures or eligibility</strong> — a package, stipend or CGPA/branch
            requirement that does not match the actual notice.
          </li>
          <li>
            <strong>Outdated listing</strong> — a drive whose deadline has passed or that is already
            over but still appears active.
          </li>
          <li>
            <strong>Missing notice</strong> — a job or announcement you received that never appeared
            on the site.
          </li>
          <li>
            <strong>Broken page</strong> — a link that fails, a page that will not load, or a screen
            that renders incorrectly on your device.
          </li>
        </ul>
        <p>
          Include the page you were on (the web address), what is wrong, and what the notice
          actually said — that is usually enough to fix it in one pass.
        </p>
      </StaticPageSection>

      <StaticPageSection title="Please do not send personal data">
        <p>
          A report only needs a web address and a description of the problem. Do not send passwords,
          login details or private documents — nothing on this site requires them, and reports never
          need them either.
        </p>
      </StaticPageSection>
    </StaticPage>
  );
}
