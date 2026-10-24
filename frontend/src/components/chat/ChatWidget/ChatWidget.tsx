import { useState, useEffect } from 'react';
import { Icon } from '../../common/Icon/Icon';
import './ChatWidget.scss';

/**
 * Placement Assistant teaser — compact, feel-good announcement card.
 * Designed to fit completely on all viewports with zero internal scrolling.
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
          <div
            className="chat-widget__panel"
            role="dialog"
            aria-modal="true"
            aria-label="Placement Assistant — coming soon"
          >
            {/* Header */}
            <div className="chat-widget__head">
              <div className="chat-widget__head-icon" aria-hidden="true">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
                  <path
                    d="M12 2a2 2 0 0 1 2 2c0 .74-.4 1.39-1 1.73V7h1a7 7 0 0 1 7 7h1a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1h-1v1a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-1H2a1 1 0 0 1-1-1v-3a1 1 0 0 1 1-1h1a7 7 0 0 1 7-7h1V5.73c-.6-.34-1-.99-1-1.73a2 2 0 0 1 2-2z"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <circle cx="9" cy="13" r="1.25" fill="currentColor" />
                  <circle cx="15" cy="13" r="1.25" fill="currentColor" />
                  <path d="M10 17h4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                </svg>
              </div>
              <div className="chat-widget__head-meta">
                <span className="chat-widget__head-title">Placement Assistant</span>
                <span className="chat-widget__teaser-badge">Under development</span>
              </div>
              <button
                type="button"
                className="chat-widget__close"
                aria-label="Close"
                onClick={() => setOpen(false)}
              >
                <Icon name="x" size={17} />
              </button>
            </div>

            {/* Teaser Body — compact, zero-scrolling layout */}
            <div className="chat-widget__body">
              <div className="chat-widget__hero">
                <div className="chat-widget__mascot" aria-hidden="true">
                  <svg width="48" height="48" viewBox="0 0 56 56" fill="none">
                    {/* Soft background halo */}
                    <circle cx="28" cy="28" r="26" fill="var(--ui-accent-soft)" opacity="0.65" />
                    {/* Antenna */}
                    <line x1="28" y1="13" x2="28" y2="8" stroke="var(--ui-accent)" strokeWidth="2.5" strokeLinecap="round" />
                    <circle cx="28" cy="7" r="3.5" fill="var(--ui-accent)" />
                    <circle cx="28" cy="7" r="1.5" fill="#fff" />
                    {/* Robot head */}
                    <rect x="11" y="13" width="34" height="28" rx="14" fill="var(--ui-surface)" stroke="var(--ui-accent)" strokeWidth="2" />
                    {/* Ear pieces */}
                    <rect x="7" y="22" width="4" height="10" rx="2" fill="var(--ui-accent)" />
                    <rect x="45" y="22" width="4" height="10" rx="2" fill="var(--ui-accent)" />
                    {/* Visor display */}
                    <rect x="15" y="17" width="26" height="20" rx="9" fill="var(--ui-ink)" />
                    {/* Curved smiling cyan eyes */}
                    <path d="M19 26c1-2.2 3-2.2 4 0" stroke="#38bdf8" strokeWidth="2.2" strokeLinecap="round" />
                    <path d="M33 26c1-2.2 3-2.2 4 0" stroke="#38bdf8" strokeWidth="2.2" strokeLinecap="round" />
                    {/* Rosy cheeks */}
                    <circle cx="19" cy="30" r="1.5" fill="#f43f5e" opacity="0.8" />
                    <circle cx="37" cy="30" r="1.5" fill="#f43f5e" opacity="0.8" />
                  </svg>
                </div>
                <div className="chat-widget__hero-text">
                  <p className="chat-widget__headline">
                    Your Placement Wingman is Brewing! ☕✨
                  </p>
                  <p className="chat-widget__sub">
                    Directly trained on verified JIIT placement records — accurate cutoffs, CTC insights &amp; zero hallucinations.
                  </p>
                </div>
              </div>

              {/* Highlights 2x2 chips */}
              <div className="chat-widget__chips" aria-label="Upcoming capabilities">
                <span className="chat-widget__chip">
                  <span className="chat-widget__chip-dot" />
                  Verified JIIT Records
                </span>
                <span className="chat-widget__chip">
                  <span className="chat-widget__chip-dot" />
                  Instant Eligibility Check
                </span>
                <span className="chat-widget__chip">
                  <span className="chat-widget__chip-dot" />
                  Package &amp; Role Insights
                </span>
                <span className="chat-widget__chip">
                  <span className="chat-widget__chip-dot" />
                  100% Grounded — No Fluff
                </span>
              </div>

              {/* Cheesy feel-good footer */}
              <div className="chat-widget__foot">
                <span className="chat-widget__foot-badge">🚀 Almost Ready</span>
                <span className="chat-widget__foot-text">
                  Hang tight — dropping soon for the batch!
                </span>
              </div>
            </div>
          </div>
        </>
      )}

      <button
        id="chat-launcher"
        type="button"
        className={[
          'chat-widget__launcher',
          open ? 'is-open' : '',
        ].filter(Boolean).join(' ')}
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
