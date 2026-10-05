import type { ReactNode } from 'react';
import { StateShell } from '../StateShell/StateShell';

interface NotFoundStateProps {
  title?: string;
  description?: string;
  action?: ReactNode;
  /** See {@link StateShellProps.heading} — the catch-all route passes 'h1'. */
  heading?: 'h1' | 'h2';
}

/** Job could not be found (API 404). */
export function NotFoundState({ title = 'Job not found', description, action, heading }: NotFoundStateProps) {
  return <StateShell icon="search" title={title} description={description} action={action} heading={heading} />;
}
