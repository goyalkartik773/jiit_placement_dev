import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Icon } from '../components/common/Icon/Icon';
import { HISTORICAL_SEASON, useSeason } from './SeasonProvider';
import './SeasonAnnouncement.scss';

/**
 * The "2025-26 archive is live" nudge — a floating marquee that baits the
 * season switch.
 *
 * Why it exists: the archived 2025-26 season is a real, useful dataset, but a
 * first-time visitor has no way to discover a switcher they never saw. This bar
 * announces the archive on arrival and turns that discovery into one tap. The
 * copy is deliberately a little provocative ("Think last year was easier? Prove
 * it.") because a neutral "data is available" line gets ignored.
 *
 * Three deliberate rules:
 *
 *   1. LIVE ONLY, NEVER IN THE ARCHIVE. Showing "come see 2025-26" while the
 *      reader is already in 2025-26 would be nonsense, and it would blur the
 *      one rule this whole feature protects — the two seasons never mix. So the
 *      bar self-hides the moment `isLive` is false.
 *
 *   2. A FLOATING OVERLAY, NOT A FULL-WIDTH BAR. The shell already floats the
 *      season dock, the archive ribbon and the guard as `position: fixed`
 *      overlays. A top-center pill keeps that contract: it never reflows the
 *      page, never covers the header, and clears the top-right dock by sitting
 *      just below it. (A full-bleed ticker would have to push the whole app
 *      down and would slide text under the dock.)
 *
 *   3. DISMISS IS HONOURED, NOT NAGGED. Closing it — or acting on it — is
 *      remembered in localStorage so it never becomes wallpaper. The key is
 *      versioned by the season it advertises, so a future archive can run its
 *      own announcement without inheriting this one's dismissal.
 */

const ANNOUNCE_STORAGE_KEY = 'jiit-placement-announce-202526';

/**
 * The scrolling copy. The real 2025-26 headline (734 placed / 946 offers) is
 * the bait: it makes the comparison concrete instead of abstract.
 */
const SEGMENTS = [
  'The 2025-26 archive is live',
  '734 placed · 946 offers, a full season on record',
  'Think last year was easier? Prove it.',
  'See which companies hired in BOTH seasons',
  'One tap to rewind a whole year',
];

export function SeasonAnnouncement() {
  const { isLive, setSeason } = useSeason();
  const { pathname } = useLocation();
  const [visible, setVisible] = useState(false);

  // Decide once on mount: show unless this reader already dismissed it. Storage
  // can throw (private mode, blocked cookies) — fail open so the announcement
  // still reaches them rather than silently disappearing.
  useEffect(() => {
    try {
      setVisible(localStorage.getItem(ANNOUNCE_STORAGE_KEY) !== '1');
    } catch {
      setVisible(true);
    }
  }, []);

  const dismiss = () => {
    setVisible(false);
    try {
      localStorage.setItem(ANNOUNCE_STORAGE_KEY, '1');
    } catch {
      /* storage blocked; hiding for this render is enough */
    }
  };

  const compare = () => {
    setSeason(HISTORICAL_SEASON);
    dismiss();
  };

  if (!isLive) return null;
  if (pathname.startsWith('/admin')) return null;
  if (!visible) return null;

  // Two identical halves so a -50% translate loops seamlessly.
  const track = [...SEGMENTS, ...SEGMENTS];

  return (
    <aside className="season-announce" role="region" aria-label="New: the 2025-26 placement archive">
      <span className="season-announce__badge">
        <Icon name="zap" size={13} />
        New
      </span>

      {/* Visible text is decorative repetition, so the moving track is hidden
          from assistive tech and a single static sentence carries the meaning. */}
      <p className="season-announce__sr">
        The 2025-26 placement archive is now live — 734 students placed across 946 offers.
        Switch seasons to compare it with the current 2026-27 season.
      </p>
      <div className="season-announce__marquee" aria-hidden="true">
        <div className="season-announce__track">
          {track.map((segment, index) => (
            <span key={`${segment}-${index}`} className="season-announce__seg">
              {segment}
              <span className="season-announce__dot">◆</span>
            </span>
          ))}
        </div>
      </div>

      <button type="button" className="season-announce__cta" onClick={compare}>
        Compare
        <Icon name="chevron-right" size={15} />
      </button>

      <button
        type="button"
        className="season-announce__close"
        aria-label="Dismiss the 2025-26 announcement"
        onClick={dismiss}
      >
        <Icon name="x" size={15} />
      </button>
    </aside>
  );
}
