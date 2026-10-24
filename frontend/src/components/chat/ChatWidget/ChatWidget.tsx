import { useState, useEffect } from 'react';
import { Icon } from '../../common/Icon/Icon';
import './ChatWidget.scss';

/**
 * Placement Assistant teaser — shown while the grounded chatbot backend is
 * being built. The real widget will replace this drop-in once the backend is
 * live; the launcher position and panel shell are already final so the
 * transition will be seamless.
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
            className="chat-widget__panel chat-widget__panel--teaser"
            role="dialog"
            aria-modal="true"
            aria-label="Placement Assistant — coming soon"
          >
          {/* header */}
          <div className="chat-widget__head">
            <div className="chat-widget__head-icon" aria-hidden="true">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                {/* stylised AI-spark glyph */}
                <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="1.6" />
                <path d="M12 7v2M12 15v2M7 12h2M15 12h2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                <circle cx="12" cy="12" r="2.5" fill="currentColor" />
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

          {/* body */}
          <div className="chat-widget__teaser-body">
            {/* hero copy */}
            <div className="chat-widget__teaser-hero">
              <div className="chat-widget__teaser-orb" aria-hidden="true">
                <svg width="64" height="64" viewBox="0 0 64 64" fill="none">
                  {/* outer glow ring */}
                  <circle cx="32" cy="32" r="28" stroke="var(--ui-accent)" strokeWidth="1" strokeDasharray="4 6" opacity="0.35" />
                  {/* middle ring */}
                  <circle cx="32" cy="32" r="20" stroke="var(--ui-accent)" strokeWidth="1.2" opacity="0.55" />
                  {/* core */}
                  <circle cx="32" cy="32" r="13" fill="var(--ui-accent-soft)" />
                  {/* spark cross */}
                  <path d="M32 22v6M32 36v6M22 32h6M36 32h6" stroke="var(--ui-accent)" strokeWidth="2" strokeLinecap="round" />
                  <circle cx="32" cy="32" r="3.5" fill="var(--ui-accent)" />
                  {/* orbiting dot */}
                  <circle cx="32" cy="10" r="3" fill="var(--ui-accent)" opacity="0.8" className="chat-widget__teaser-dot" />
                </svg>
              </div>

              <p className="chat-widget__teaser-headline">
                Ask anything about placements —<br />
                <em>real answers, real data.</em>
              </p>
              <p className="chat-widget__teaser-sub">
                We're building a grounded AI assistant that answers directly
                from verified JIIT placement records. No hallucinations,
                no guesswork — only what the data actually says.
              </p>
            </div>

            {/* sample question bubbles */}
            <div className="chat-widget__teaser-bubbles" aria-hidden="true">
              <div className="chat-widget__teaser-bubble">Which companies are currently hiring?</div>
              <div className="chat-widget__teaser-bubble chat-widget__teaser-bubble--right">Am I eligible for Amazon?</div>
              <div className="chat-widget__teaser-bubble">What's the highest package this year?</div>
            </div>

            {/* progress checklist */}
            <ul className="chat-widget__teaser-checklist" aria-label="Development progress">
              <li className="chat-widget__teaser-check is-done">
                <span className="chat-widget__teaser-check-dot" />
                Placement data integration
              </li>
              <li className="chat-widget__teaser-check is-done">
                <span className="chat-widget__teaser-check-dot" />
                Grounding &amp; source citations
              </li>
              <li className="chat-widget__teaser-check is-active">
                <span className="chat-widget__teaser-check-dot" />
                Backend API &amp; answer pipeline
              </li>
              <li className="chat-widget__teaser-check">
                <span className="chat-widget__teaser-check-dot" />
                UI polish &amp; final testing
              </li>
            </ul>

            <p className="chat-widget__teaser-cta">
              🚀 &nbsp;<strong>Coming soon.</strong>&nbsp; Stay tuned — it's almost here.
            </p>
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
