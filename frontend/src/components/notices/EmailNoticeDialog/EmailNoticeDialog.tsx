import { useRef } from 'react';
import { createPortal } from 'react-dom';
import { ErrorState } from '../../common/ErrorState/ErrorState';
import { Icon } from '../../common/Icon/Icon';
import { Skeleton } from '../../common/Skeleton/Skeleton';
import { useDialogFocus } from '../../common/Dialog/useDialogFocus';
import { EmailNoticeDetail } from '../EmailNoticeDetail/EmailNoticeDetail';
import { classificationLabelOf, type NoticeMarks } from '../NoticeRow/NoticeRow';
import type { EmailNoticeDetail as EmailNoticeDetailData } from '../../../types/dashboard.types';
import './EmailNoticeDialog.scss';

/** Loading state of the overlay, shaped like the panel it feeds. */
function ReadingSkeleton() {
  return (
    <div className="ewdlg__skel" role="status">
      <span className="sr-only">Loading this notice…</span>
      <Skeleton width="full" height="md" shape="rect" />
      <Skeleton width="full" height="lg" shape="rect" />
      <Skeleton width="sm" height="xs" shape="pill" />
      <Skeleton width="full" height="lg" shape="rect" />
      <Skeleton width="full" height="lg" shape="rect" />
      <Skeleton width="full" height="md" shape="rect" />
    </div>
  );
}

interface EmailNoticeDialogProps {
  detail: EmailNoticeDetailData | null;
  loading: boolean;
  /** `null` while there is nothing to report. */
  error: string | null;
  marks: NoticeMarks;
  /** The button that opened the overlay — focus returns here on close. */
  trigger: HTMLElement | null;
  onClose: () => void;
  onRetry: () => void;
  onToggleStar: () => void;
  onToggleArchive: () => void;
  onToggleUnread: () => void;
}

/**
 * The full email, in an overlay.
 *
 * WHY A DIALOG. The list is a Superset-style card list you skim; a
 * shortlist mail is a subject, an address block, a body, a funnel and up to
 * 1,200 student rows. Those two jobs cannot share one column — expanding a
 * notice inline pushes the card you just read off the screen and leaves you
 * closing it to get back. The overlay takes the whole viewport width instead,
 * and the list behind it is exactly where it was.
 *
 * The panel owns ONE scrollbar (`.ewdlg__scroll`), and `EmailNoticeDetail`
 * supplies the sticky action bar inside it — the same arrangement the
 * reading pane had, minus the pane. Its `--ews-*` palette lives on `:root`,
 * not on the page, precisely so this portalled subtree can use it.
 *
 * Escape, focus trap, scroll lock and focus return come from the shared
 * `useDialogFocus` — the same three dialogs on the shell already use.
 */
export function EmailNoticeDialog({
  detail,
  loading,
  error,
  marks,
  trigger,
  onClose,
  onRetry,
  onToggleStar,
  onToggleArchive,
  onToggleUnread,
}: EmailNoticeDialogProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  useDialogFocus({ panelRef, onClose, trigger });

  const label = detail
    ? (detail.classificationlabel ?? '').trim() || classificationLabelOf(detail.classification)
    : 'Email notice';

  return createPortal(
    <div className="ewdlg">
      <button type="button" className="ewdlg__scrim" aria-label="Close" onClick={onClose} />

      <div
        className="ewdlg__panel"
        role="dialog"
        aria-modal="true"
        aria-label={detail ? detail.subject : 'Email notice'}
        ref={panelRef}
        tabIndex={-1}
      >
        <header className="ewdlg__head">
          <div className="ewdlg__id">
            <p className="ewdlg__eyebrow">{label}</p>
            {detail?.company ? <p className="ewdlg__company">{detail.company}</p> : null}
          </div>
          <button type="button" className="ewdlg__close" aria-label="Close notice" onClick={onClose}>
            <Icon name="x" size={17} />
          </button>
        </header>

        <div className="ewdlg__scroll">
          {loading ? (
            <ReadingSkeleton />
          ) : error && !detail ? (
            <ErrorState title="Could not load this email" message={error} onRetry={onRetry} />
          ) : detail ? (
            <EmailNoticeDetail
              detail={detail}
              onBack={onClose}
              marks={marks}
              onToggleStar={onToggleStar}
              onToggleArchive={onToggleArchive}
              onToggleUnread={onToggleUnread}
            />
          ) : null}
        </div>
      </div>
    </div>,
    document.body,
  );
}
