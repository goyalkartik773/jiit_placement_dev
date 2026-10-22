import { useEffect, useRef } from 'react';
import { Icon } from '../components/common/Icon/Icon';
import './SeasonGuard.scss';

/**
 * Shown ONLY in the archived season, and ONLY when the running backend is too
 * old to serve it (the one historical-only endpoint,
 * /api/placements/hist/overview, returned 404 — see the probe in
 * SeasonProvider).
 *
 * It is a BLOCKING dialog, not a dismissible banner, on purpose. On a stale
 * backend the season-aware list endpoints don't exist, so those requests fall
 * through to the un-seasoned live routes: the archive would silently render
 * live 2026–27 data labelled as 2025–26 — exactly the season mixing that must
 * never happen. Refusing to render the archive until the server can actually
 * serve it is the only honest option, so the dialog names the cause, states
 * the fix, and offers the one action that is always safe: go back to the live
 * season (which every backend serves).
 *
 * The probe re-runs whenever the reader re-enters the archive, so after a
 * backend restart the dialog clears on its own — no reload needed.
 *
 * It takes `onSwitchToLive` as a prop (like `ArchivedNote`) rather than
 * reading the season context itself, so the provider can render it without a
 * circular import.
 */
export function SeasonGuard({
  visible,
  onSwitchToLive,
}: {
  visible: boolean;
  onSwitchToLive: () => void;
}) {
  const buttonRef = useRef<HTMLButtonElement>(null);

  // Land focus on the only action so keyboard and screen-reader users meet
  // the explanation, not the page behind the scrim.
  useEffect(() => {
    if (visible) buttonRef.current?.focus();
  }, [visible]);

  if (!visible) return null;

  return (
    <div className="season-guard" role="alertdialog" aria-modal="true" aria-labelledby="season-guard-title">
      <div className="season-guard__scrim" aria-hidden="true" />
      <div className="season-guard__card">
        <span className="season-guard__badge" aria-hidden="true">
          <Icon name="alert-circle" size={22} />
        </span>

        <div className="season-guard__copy">
          <h2 className="season-guard__title" id="season-guard-title">
            This backend can’t show the 2025–26 archive
          </h2>
          <p className="season-guard__text">
            The backend answering these requests is an <strong>older build</strong> — it has no{' '}
            <span className="season-guard__code">2025–26</span> archive API, so archived screens
            would either error out or silently show <strong>live 2026–27 data</strong>. Mixing the
            seasons is worse than not showing them, so the archive stays closed until the server can
            actually serve it.
          </p>
          <p className="season-guard__text">
            <strong>Fix:</strong> restart the backend with the current build
            (<span className="season-guard__code">dotnet run</span>), then switch back to{' '}
            <span className="season-guard__code">2025–26</span>. The live season is unaffected.
          </p>
        </div>

        <div className="season-guard__actions">
          <button
            ref={buttonRef}
            type="button"
            className="season-guard__primary"
            onClick={onSwitchToLive}
          >
            <Icon name="zap" size={15} />
            Switch to live season
          </button>
        </div>
      </div>
    </div>
  );
}
