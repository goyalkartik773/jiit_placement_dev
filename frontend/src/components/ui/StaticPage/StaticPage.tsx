import { useId, type ReactNode } from 'react';
import './StaticPage.scss';

interface StaticPageProps {
  children: ReactNode;
}

/**
 * Wrapper for the text-only pages (About / Contact / Privacy).
 *
 * Those three screens share one job — paragraphs, short lists and the odd
 * link, with no fetch and no state — so they share one shell and one
 * stylesheet instead of shipping three near-identical copies that drift
 * apart. `PageHeader` still owns the page's single `<h1>`; this component
 * owns only the column of sections underneath it.
 */
export function StaticPage({ children }: StaticPageProps) {
  return <div className="page static-page">{children}</div>;
}

interface StaticPageSectionProps {
  title: string;
  children: ReactNode;
}

/**
 * One `<section>` of a static page, headed by the page's only `<h2>`s.
 * The section takes its accessible name FROM that visible heading
 * (`aria-labelledby`), so screen readers hear the heading once, not twice.
 */
export function StaticPageSection({ title, children }: StaticPageSectionProps) {
  const titleId = useId();
  return (
    <section className="static-page__section" aria-labelledby={titleId}>
      <h2 id={titleId} className="static-page__section-title">
        {title}
      </h2>
      <div className="static-page__body">{children}</div>
    </section>
  );
}
