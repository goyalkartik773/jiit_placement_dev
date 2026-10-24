import { Link } from 'react-router-dom';
import './Footer.scss';

/**
 * Page footer — one credit line, the information links and the data-source
 * note. The About / Contact / Privacy links live here rather than in the
 * left rail: they are site information, not placement screens, and the rail
 * is reserved for the data the site exists to show.
 */
export function Footer() {
  return (
    <footer className="app-footer">
      <div className="app-footer__inner">
        <span>JIIT Placements, Unfiltered — No Filters. No Hiding.</span>
        <nav className="app-footer__nav" aria-label="Site information">
          <Link className="app-footer__link" to="/about">
            About
          </Link>
          <Link className="app-footer__link" to="/contact">
            Contact
          </Link>
          <Link className="app-footer__link" to="/privacy">
            Privacy
          </Link>
        </nav>
        <span className="app-footer__meta">Jobs and documents served live from the placement API</span>
      </div>
    </footer>
  );
}
