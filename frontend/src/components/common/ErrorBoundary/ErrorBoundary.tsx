import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Icon } from '../Icon/Icon';
import './ErrorBoundary.scss';

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  error: Error | null;
}

/**
 * Catches render-time crashes and shows a real page instead of a blank one.
 *
 * Without this, any unhandled render error unmounts the whole tree and the
 * browser is left showing whatever the shell had painted — on most routes,
 * nothing. The boundary sits around the routed content in `App.tsx`, so one
 * broken screen no longer takes the tab with it.
 *
 * Deliberately a class component: React still has no hook equivalent of
 * `componentDidCatch`, and there is no error here worth a new dependency.
 *
 * The fallback uses plain anchors (`window.location`) rather than router
 * links on purpose — the router's own state is exactly what may have broken,
 * and a full navigation is also the fastest way out of a corrupted store.
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    // Kept as a console error rather than a toast or an API report: the
    // toast layer lives inside the tree this boundary just replaced, and
    // there is no error-reporting endpoint to post to.
    console.error('Unhandled render error:', error, info.componentStack);
  }

  private reload = (): void => {
    window.location.reload();
  };

  private goHome = (): void => {
    window.location.assign('/');
  };

  render() {
    if (this.state.error === null) return this.props.children;

    return (
      <div className="error-boundary" role="alert">
        <div className="error-boundary__card">
          <span className="error-boundary__icon" aria-hidden="true">
            <Icon name="alert-circle" size={22} />
          </span>
          <h1 className="error-boundary__title">Something went wrong</h1>
          <p className="error-boundary__message">
            This page hit an unexpected error and could not finish rendering. Reloading usually
            fixes it; if it does not, the dashboard is a safe place to start over.
          </p>
          <div className="error-boundary__actions">
            <button type="button" className="error-boundary__btn error-boundary__btn--primary" onClick={this.reload}>
              Reload the page
            </button>
            <button type="button" className="error-boundary__btn" onClick={this.goHome}>
              Go to the dashboard
            </button>
          </div>
        </div>
      </div>
    );
  }
}
