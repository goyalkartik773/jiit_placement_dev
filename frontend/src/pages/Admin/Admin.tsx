import { useCallback, useState } from 'react';
import { ActivityFeed } from '../../components/admin/ActivityFeed/ActivityFeed';
import { AdminLogin } from '../../components/admin/AdminLogin/AdminLogin';
import { InventoryStrip } from '../../components/admin/InventoryStrip/InventoryStrip';
import { WorkersPanel } from '../../components/admin/WorkersPanel/WorkersPanel';
import { Button } from '../../components/common/Button/Button';
import { useToast } from '../../components/common/Toast/Toast';
import { useActivity } from '../../hooks/useActivity';
import { useAdminOverview } from '../../hooks/useAdminOverview';
import { adminLogout, clearAdminToken, getAdminToken, getAdminUsername } from '../../services/adminService';
import type { AdminWorkerId } from '../../types/admin.types';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './Admin.scss';

/** Two-letter monogram of the signed-in admin — read from the session, never invented. */
function monogram(username: string | null): string {
  if (!username) return 'AD';
  const local = username.split('@')[0] ?? '';
  return (local.slice(0, 2) || 'ad').toUpperCase();
}

/**
 * Admin console (container): sign-in gate, then one column —
 * header → system health + services + live console → inventory → activity.
 *
 * The page is a VIEW on top of the API: it polls the worker roster, tails one
 * SSE log stream for the selected service and loads the stored activity feed.
 * Nothing here keeps a worker alive — closing or refreshing the tab stops
 * only this page's log stream, and logging out never touches a service.
 */
export function Admin() {
  useDocumentTitle('Admin Console');
  const { showToast } = useToast();
  const [token, setToken] = useState<string | null>(() => getAdminToken());
  const [selectedWorker, setSelectedWorker] = useState<AdminWorkerId>('imap');

  // Parallel 401s must only sign out once.
  const handleUnauthorized = useCallback(() => {
    if (!getAdminToken()) return;
    clearAdminToken();
    setToken(null);
    showToast('Your session ended. Please sign in again.', 'error');
  }, [showToast]);

  const overview = useAdminOverview(token, handleUnauthorized);
  const activity = useActivity(token, handleUnauthorized);
  const { reload: reloadOverview } = overview;
  const { reload: reloadActivity } = activity;

  // A control verb or a finished run changes both the counts and the feed.
  const handleRunChanged = useCallback(() => {
    reloadOverview();
    reloadActivity();
  }, [reloadOverview, reloadActivity]);

  const handleLogin = useCallback((nextToken: string) => {
    setToken(nextToken);
  }, []);

  const handleLogout = useCallback(async (): Promise<void> => {
    try {
      await adminLogout();
    } finally {
      setToken(null);
      showToast('Signed out.', 'success');
    }
  }, [showToast]);

  const handleRefresh = useCallback(() => {
    reloadOverview();
    reloadActivity();
    showToast('Refreshed.', 'success');
  }, [reloadOverview, reloadActivity, showToast]);

  /**
   * Activity row → "View logs": select that service and put its console on screen.
   *
   * The scroll is deferred one frame — selecting another service re-renders the
   * console (different row count, different height), and a `scrollIntoView`
   * issued in the same tick animates against the outgoing layout and gets
   * dropped, leaving the page where it was.
   */
  const handleViewLogs = useCallback((worker: AdminWorkerId) => {
    setSelectedWorker(worker);
    window.setTimeout(() => {
      // Instant jump: smooth programmatic scrolling is a no-op here, and the
      // delay already guarantees React has committed the new panel's layout.
      document.querySelector('.wconsole')?.scrollIntoView({ block: 'start' });
    }, 80);
  }, []);

  if (!token) {
    return (
      <div className="page admin-page">
        <AdminLogin onLogin={handleLogin} />
      </div>
    );
  }

  const username = getAdminUsername();

  return (
    <div className="page admin-page">
      <section className="page-head admin-page__head">
        <div className="page-head__text">
          <p className="page-head__eyebrow">Admin · Operations</p>
          <h1 className="page-head__title">
            Placement Operations
            <span className="admin-page__title-sub">Control Center</span>
          </h1>
          <p className="page-head__count">Monitor and control the automated placement pipeline.</p>
        </div>

        <div className="admin-page__actions">
          <Button
            variant="ghost"
            size="sm"
            icon="refresh"
            loading={overview.refreshing}
            onClick={handleRefresh}
          >
            Refresh
          </Button>

          <span className="admin-page__who" title={username ?? undefined}>
            <span className="admin-page__avatar" aria-hidden="true">
              {monogram(username)}
            </span>
            <span className="admin-page__user">{username ?? 'Admin'}</span>
          </span>

          <Button
            variant="ghost"
            size="sm"
            icon="logout"
            className="admin-page__logout"
            onClick={() => void handleLogout()}
          >
            Log out
          </Button>
        </div>
      </section>

      <WorkersPanel
        enabled={Boolean(token)}
        selected={selectedWorker}
        onSelect={setSelectedWorker}
        onViewLogs={handleViewLogs}
        onRunChanged={handleRunChanged}
        onUnauthorized={handleUnauthorized}
      />

      <InventoryStrip
        id="inventory"
        overview={overview.overview}
        loading={overview.initialLoading}
        error={overview.error}
        onRetry={reloadOverview}
      />

      <ActivityFeed
        id="activity"
        items={activity.items}
        totalCount={activity.totalCount}
        loading={activity.loading}
        loadingMore={activity.loadingMore}
        error={activity.error}
        hasMore={activity.hasMore}
        onLoadMore={activity.loadMore}
        onRetry={reloadActivity}
        onViewLogs={handleViewLogs}
      />
    </div>
  );
}
