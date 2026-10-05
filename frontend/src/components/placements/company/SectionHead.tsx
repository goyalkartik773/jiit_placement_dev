import type { ReactNode } from 'react';
import './SectionHead.scss';

interface SectionHeadProps {
  /** Small uppercase kicker above the title. */
  eyebrow: string;
  title: string;
  /** One sentence explaining what the section answers. */
  sub?: ReactNode;
  id: string;
  /** Right-hand slot: a period selector or a single "view all" action. */
  action?: ReactNode;
}

/**
 * One heading block for every section of the company page, so the eyebrow /
 * title / subtitle rhythm is identical from analytics to activity instead of
 * each section inventing its own scale.
 *
 * The `id` is what the section's `aria-labelledby` points at — the heading is
 * the label, never a duplicate aria-label on the region.
 */
export function SectionHead({ eyebrow, title, sub, id, action }: SectionHeadProps) {
  return (
    <header className="co-head">
      <div className="co-head__text">
        <p className="co-head__eyebrow">{eyebrow}</p>
        <h2 className="co-head__title" id={id}>
          {title}
        </h2>
        {sub ? <p className="co-head__sub">{sub}</p> : null}
      </div>
      {action ? <div className="co-head__action">{action}</div> : null}
    </header>
  );
}
