import type { ReactNode } from 'react';
import { Icon, type IconName } from '../Icon/Icon';
import './StateShell.scss';

interface StateShellProps {
  icon: IconName;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  tone?: 'neutral' | 'danger';
  role?: 'status' | 'alert';
  /** Scoped override when the shell sits somewhere it must not dominate (a sidebar card). */
  className?: string;
  /**
   * Heading level. Defaults to h2 because the shell is nearly always an empty
   * state sitting *inside* a page that already owns the h1. The catch-all
   * route uses this shell as its only visible heading, so it asks for h1 —
   * otherwise that URL has no top-level heading for a screen reader to land on.
   */
  heading?: 'h1' | 'h2';
}

/** Shared visual shell for empty / error / not-found states. */
export function StateShell({
  icon,
  title,
  description,
  action,
  tone = 'neutral',
  role = 'status',
  className,
  heading = 'h2',
}: StateShellProps) {
  const classes = ['state-shell', `state-shell--${tone}`, className].filter(Boolean).join(' ');
  const Title = heading;
  return (
    <div className={classes} role={role}>
      <span className="state-shell__icon">
        <Icon name={icon} size={26} />
      </span>
      <Title className="state-shell__title">{title}</Title>
      {description ? <p className="state-shell__description">{description}</p> : null}
      {action ? <div className="state-shell__action">{action}</div> : null}
    </div>
  );
}
