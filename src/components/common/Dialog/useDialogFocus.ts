import { useEffect, type RefObject } from 'react';

/**
 * The modal behaviour every dialog on the client shell needs, in one place:
 *
 *  · the page behind stops scrolling while it is open
 *  · the panel itself takes focus, so a screen reader announces the dialog
 *    rather than the first link inside it
 *  · Escape closes it
 *  · Tab and Shift+Tab cycle INSIDE it — a modal that leaks focus to the page
 *    behind is unusable with a keyboard
 *  · focus returns to the control that opened it on close, without which the
 *    user is dumped at the top of the document after every inspection
 *
 * Extracted from the placed-students roster when the company page needed a
 * second dialog: two copies of a focus trap is two places for it to rot.
 */

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export interface DialogFocusOptions {
  /** The focusable panel. Must be mounted before the first effect runs. */
  panelRef: RefObject<HTMLElement | null>;
  onClose: () => void;
  /**
   * The control that opened the dialog. Preferred over whatever happens to be
   * focused at close time, because a mouse click does not reliably leave the
   * button as `document.activeElement`.
   */
  trigger?: HTMLElement | null;
  /** Suppress the page scroll behind the panel. Default true. */
  lockScroll?: boolean;
}

export function useDialogFocus({ panelRef, onClose, trigger, lockScroll = true }: DialogFocusOptions): void {
  // ----- open: lock, focus the panel -------------------------------------
  useEffect(() => {
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const { overflow } = document.body.style;
    if (lockScroll) document.body.style.overflow = 'hidden';
    panelRef.current?.focus();

    return () => {
      if (lockScroll) document.body.style.overflow = overflow;
      const target = trigger && document.contains(trigger) ? trigger : previouslyFocused;
      if (target && typeof target.focus === 'function') target.focus();
    };
  }, [panelRef, trigger, lockScroll]);

  // ----- Escape + the Tab trap --------------------------------------------
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        onClose();
        return;
      }
      if (event.key !== 'Tab') return;

      const panel = panelRef.current;
      if (!panel) return;
      const focusable = Array.from(panel.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
        (element) => element.offsetParent !== null || element === document.activeElement,
      );
      if (focusable.length === 0) return;

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const active = document.activeElement;

      if (event.shiftKey && (active === first || active === panel)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (active === last || active === panel)) {
        event.preventDefault();
        first.focus();
      }
    };

    window.addEventListener('keydown', onKeyDown, true);
    return () => window.removeEventListener('keydown', onKeyDown, true);
  }, [panelRef, onClose]);
}
