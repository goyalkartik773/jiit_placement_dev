import { useEffect, useState, type ReactNode } from 'react';
import { Icon } from '../../common/Icon/Icon';
import './ChatWidget.scss';

/** Share of the build that is done — the one number both UI spots show. */
const PROGRESS_PCT = 70;

type FeatureTint = 'accent' | 'green' | 'violet' | 'amber';

interface FeatureSpec {
  key: string;
  tint: FeatureTint;
  title: string;
  desc: string;
  glyph: ReactNode;
}

/**
 * The four promises of the assistant. Glyphs are drawn in Feather's stroke
 * language (24 box, 2px round) so they sit with the rest of the app's icons;
 * the tint behind each one is a checked bg/ink pair from `_ui.scss`, so the
 * cards keep their contrast in both themes.
 */
const FEATURES: FeatureSpec[] = [
  {
    key: 'records',
    tint: 'accent',
    title: 'Verified Records',
    desc: 'Answers from actual JIIT placement data',
    glyph: (
      <>
        <ellipse cx="12" cy="6" rx="8" ry="3" />
        <path d="M4 6v12c0 1.66 3.58 3 8 3s8-1.34 8-3V6" />
        <path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3" />
      </>
    ),
  },
  {
    key: 'eligibility',
    tint: 'green',
    title: 'Eligibility Checks',
    desc: 'Find companies you qualify for',
    glyph: (
      <>
        <path d="M18 20V10" />
        <path d="M12 20V4" />
        <path d="M6 20v-6" />
      </>
    ),
  },
  {
    key: 'packages',
    tint: 'violet',
    title: 'Packages & Roles',
    desc: 'CTC trends, role details and selection counts',
    glyph: (
      <>
        <rect x="2.5" y="7.5" width="19" height="13" rx="2.5" />
        <path d="M16 20.5V6a2.5 2.5 0 0 0-2.5-2.5h-3A2.5 2.5 0 0 0 8 6v14.5" />
      </>
    ),
  },
  {
    key: 'deadlines',
    tint: 'amber',
    title: 'Deadlines & Process',
    desc: 'Important dates, rounds and criteria',
    glyph: (
      <>
        <rect x="3.5" y="5" width="17" height="16" rx="2.5" />
        <path d="M16 3v4M8 3v4M3.5 10.5h17" />
      </>
    ),
  },
];

/**
 * Placement Assistant teaser — shown while the grounded chatbot backend is
 * being built. A centered dialog: session header (avatar · title · status
 * badge · close), the hero with its speech-bubble illustration, the four
 * capability cards, and the readiness meter. The real widget will replace
 * this drop-in once the backend is live; the launcher and the panel shell
 * are already final so the transition will be seamless.
 *
 * The panel is sized to fit the viewport WITHOUT scrolling at every width —
 * the body only ever scrolls as a safety net below ~380px-tall windows.
 */
export function ChatWidget() {
  const [open, setOpen] = useState(false);

  // Close with Escape key
  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open]);

  return (
    <div className="chat-widget">
      {open && (
        <>
          <div
            className="chat-widget__backdrop"
            onClick={() => setOpen(false)}
            aria-hidden="true"
          />
          {/* Grid-centered stage: it owns no transform, so the panel's entry
              animation can animate freely; pointer-events pass through it to
              the backdrop and the launcher underneath. */}
          <div className="chat-widget__center">
            <div
              className="chat-widget__panel"
              role="dialog"
              aria-modal="true"
              aria-labelledby="chat-widget-title"
            >
              {/* header */}
              <div className="chat-widget__head">
                <span className="chat-widget__avatar" aria-hidden="true">
                  <svg width="30" height="30" viewBox="0 0 32 32" fill="none" focusable="false">
                    <path d="M16 5.5V8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                    <circle cx="16" cy="4" r="2" fill="currentColor" />
                    <rect x="3" y="12.5" width="3" height="7" rx="1.5" fill="currentColor" />
                    <rect x="26" y="12.5" width="3" height="7" rx="1.5" fill="currentColor" />
                    <rect x="7" y="8" width="18" height="15.5" rx="5.5" fill="currentColor" />
                    <circle cx="12.6" cy="14.5" r="2.3" fill="var(--ui-accent-soft)" />
                    <circle cx="19.4" cy="14.5" r="2.3" fill="var(--ui-accent-soft)" />
                    <path
                      d="M13.4 18.8c1.6 1.3 3.6 1.3 5.2 0"
                      stroke="var(--ui-accent-soft)"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                    />
                    <rect x="13" y="24" width="6" height="3.5" rx="1.5" fill="currentColor" />
                  </svg>
                </span>
                <div className="chat-widget__head-meta">
                  <span className="chat-widget__head-title" id="chat-widget-title">
                    Placement Assistant
                  </span>
                  <span className="chat-widget__badge">
                    <span className="chat-widget__badge-dot" aria-hidden="true" />
                    Under development
                  </span>
                </div>
                <button
                  type="button"
                  className="chat-widget__close"
                  aria-label="Close"
                  onClick={() => setOpen(false)}
                >
                  <Icon name="x" size={16} />
                </button>
              </div>

              {/* body */}
              <div className="chat-widget__body">
                {/* hero: copy left, speech-bubble illustration right */}
                <section className="chat-widget__hero">
                  <div className="chat-widget__hero-text">
                    <h2 className="chat-widget__hero-title">
                      Your Placement Assistant
                      <span className="chat-widget__hero-title-accent">is almost here.</span>
                    </h2>
                    <p className="chat-widget__hero-sub">
                      We're building an AI assistant that answers your placement questions using
                      only this site's verified records.
                    </p>
                  </div>

                  {/* Decorative: a live chat bubble over the ghost of one, with
                      pop strokes and sparkles. Token-fed fills, so it flips
                      with the theme and the season like everything else. */}
                  <div className="chat-widget__hero-art" aria-hidden="true">
                    <svg viewBox="0 0 220 150" fill="none" focusable="false">
                      {/* ghost bubble (behind, left) */}
                      <path d="M32 126v14l14-14z" fill="var(--ui-pill)" />
                      <rect x="10" y="54" width="104" height="72" rx="18" fill="var(--ui-pill)" />
                      <rect x="26" y="74" width="72" height="7" rx="3.5" fill="var(--ui-border)" />
                      <rect x="26" y="90" width="52" height="7" rx="3.5" fill="var(--ui-border)" />
                      {/* pop strokes */}
                      <path
                        d="M74 12v16"
                        stroke="var(--ui-tint-violet-ink)"
                        strokeWidth="5"
                        strokeLinecap="round"
                      />
                      <path
                        d="M90 6v16"
                        stroke="var(--ui-accent-solid)"
                        strokeWidth="5"
                        strokeLinecap="round"
                      />
                      <path
                        d="M106 12v14"
                        stroke="var(--ui-accent-solid)"
                        strokeWidth="5"
                        strokeLinecap="round"
                      />
                      {/* live bubble */}
                      <path d="M100 116v22l22-22z" fill="var(--ui-accent-solid)" />
                      <rect x="78" y="40" width="124" height="76" rx="20" fill="var(--ui-accent-solid)" />
                      <circle cx="114" cy="78" r="6" fill="#fff" />
                      <circle cx="140" cy="78" r="6" fill="#fff" />
                      <circle cx="166" cy="78" r="6" fill="#fff" />
                      {/* sparkles */}
                      <path
                        d="M204 8l4 8 8 4-8 4-4 8-4-8-8-4 8-4z"
                        fill="var(--ui-accent-solid)"
                      />
                      <path
                        d="M190 127l3 6 6 3-6 3-3 6-3-6-6-3 6-3z"
                        fill="var(--ui-accent-solid)"
                      />
                    </svg>
                  </div>
                </section>

                {/* capability cards */}
                <ul className="chat-widget__features">
                  {FEATURES.map((feature) => (
                    <li className="chat-widget__feature" key={feature.key}>
                      <span
                        className={`chat-widget__feature-icon chat-widget__feature-icon--${feature.tint}`}
                        aria-hidden="true"
                      >
                        <svg
                          width="18"
                          height="18"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          focusable="false"
                        >
                          {feature.glyph}
                        </svg>
                      </span>
                      <span className="chat-widget__feature-text">
                        <span className="chat-widget__feature-title">{feature.title}</span>
                        <span className="chat-widget__feature-desc">{feature.desc}</span>
                      </span>
                    </li>
                  ))}
                </ul>

                {/* readiness meter */}
                <section className="chat-widget__progress" aria-label="Development progress">
                  <span className="chat-widget__progress-icon" aria-hidden="true">
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      focusable="false"
                    >
                      <circle cx="12" cy="12" r="9" />
                      <path d="M12 7v5l3.5 2" />
                    </svg>
                  </span>
                  <div className="chat-widget__progress-copy">
                    <span className="chat-widget__progress-title">Almost Ready</span>
                    <span className="chat-widget__progress-desc">
                      Our team is putting the final touches. Stay tuned — this feature will be live
                      soon!
                    </span>
                  </div>
                  <div className="chat-widget__progress-meter">
                    <div
                      className="chat-widget__progress-track"
                      role="progressbar"
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-valuenow={PROGRESS_PCT}
                      aria-label="Launch progress"
                    >
                      <span
                        className="chat-widget__progress-fill"
                        style={{ width: `${PROGRESS_PCT}%` }}
                      />
                    </div>
                    <span className="chat-widget__progress-pct">{PROGRESS_PCT}%</span>
                  </div>
                </section>
              </div>
            </div>
          </div>
        </>
      )}

      <button
        id="chat-launcher"
        type="button"
        className={['chat-widget__launcher', open ? 'is-open' : ''].filter(Boolean).join(' ')}
        aria-label={open ? 'Close Placement Assistant' : 'Open Placement Assistant (coming soon)'}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? <Icon name="x" size={20} /> : <Icon name="message" size={20} />}
        {!open && <span className="chat-widget__launcher-pip" aria-hidden="true" />}
      </button>
    </div>
  );
}
