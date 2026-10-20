import { useCallback, useEffect, useMemo, useState, type Dispatch, type SetStateAction } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useDebounce } from '../../hooks/useDebounce';
import { useEmailNoticeDetail } from '../../hooks/useEmailNoticeDetail';
import { useEmailNotices } from '../../hooks/useEmailNotices';
import { Button } from '../../components/common/Button/Button';
import { EmptyState } from '../../components/common/EmptyState/EmptyState';
import { ErrorState } from '../../components/common/ErrorState/ErrorState';
import { Icon } from '../../components/common/Icon/Icon';
import { ListSkeleton } from '../../components/common/ListSkeleton/ListSkeleton';
import { SearchField } from '../../components/common/SearchField/SearchField';
import { Pagination } from '../../components/jobs/Pagination/Pagination';
import { EmailNoticeCard } from '../../components/notices/EmailNoticeCard/EmailNoticeCard';
import { EmailNoticeDialog } from '../../components/notices/EmailNoticeDialog/EmailNoticeDialog';
import { classificationLabelOf, type NoticeMarks } from '../../components/notices/NoticeRow/NoticeRow';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './EmailNotices.scss';

const DEFAULT_PAGE_SIZE = 20;

/**
 * Email notices — a Superset-style card list with the full email behind a
 * modal overlay.
 *
 * THE LIST and THE OVERLAY do different jobs. The list is for skimming:
 * every notice is a card carrying its classification, subject, a two-line
 * teaser and one READ MORE control, the same anatomy the Superset notice
 * card uses so the two notice screens read as one product. The overlay is
 * for reading: it takes up to 980px × 90vh and holds the address block, the
 * body, the selection funnel and the student table — a shortlist mail names
 * up to 1,200 students, which no inline disclosure inside a list could
 * carry without pushing that list off the screen.
 *
 * Two things deliberately do not live here:
 *
 *   - SELECTION IS THE URL. `?notice=<id>` is the source of truth, so a
 *     notice can be linked to, survives a reload, works when deep-linked
 *     from outside the list (the id is not validated against the current
 *     page — the API takes it directly), and makes "Copy link" in the
 *     action bar a real action rather than a decorative one. It now also
 *     decides whether the overlay is open.
 *
 *   - TRIAGE IS SESSION-LOCAL. Star / Archive / Mark unread are backed by
 *     three Sets in this component and nothing else: there is no endpoint for
 *     them in `noticeService`, and inventing persistence would be claiming a
 *     durability the app does not have. Archiving is therefore always
 *     reversible from a control that is on screen the moment anything is
 *     archived — no notice can disappear without a visible way back.
 */
export function EmailNotices() {
  useDocumentTitle('Email Notices');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);
  const [searchInput, setSearchInput] = useState('');
  const [type, setType] = useState('');

  const debouncedSearch = useDebounce(searchInput, 400);
  const search = debouncedSearch.trim();

  // A new search or a new classification always restarts at page 1.
  useEffect(() => {
    setPage(1);
  }, [search]);

  useEffect(() => {
    setPage(1);
  }, [type]);

  const { data, initialLoading, refreshing, error, reload } = useEmailNotices(page, pageSize, search, type);

  // If the current page exceeds the available range, snap back to the last one.
  useEffect(() => {
    if (data && page > data.totalPages) setPage(Math.max(1, data.totalPages));
  }, [data, page]);

  // ----- selection, kept in the query string ---------------------------------
  const [params, setParams] = useSearchParams();
  const selectedId = params.get('notice');

  // The control that opened the overlay, so `useDialogFocus` can hand focus
  // back to it on close. Deep links have no trigger, which is the documented
  // fallback case in that hook.
  const [openTrigger, setOpenTrigger] = useState<HTMLElement | null>(null);

  const openNotice = useCallback(
    (id: string, trigger: HTMLElement | null = null) => {
      setOpenTrigger(trigger);
      const next = new URLSearchParams(params);
      next.set('notice', id);
      // replace, not push: stepping through a list should not bury the Back
      // button under one history entry per card.
      setParams(next, { replace: true });
    },
    [params, setParams],
  );

  const closeNotice = useCallback(() => {
    const next = new URLSearchParams(params);
    next.delete('notice');
    setParams(next, { replace: true });
  }, [params, setParams]);

  const { detail, loading: detailLoading, error: detailError, reload: reloadDetail } = useEmailNoticeDetail(selectedId);

  // ----- session-local triage ------------------------------------------------
  const [starred, setStarred] = useState<ReadonlySet<string>>(() => new Set());
  const [archived, setArchived] = useState<ReadonlySet<string>>(() => new Set());
  const [unread, setUnread] = useState<ReadonlySet<string>>(() => new Set());
  const [showArchived, setShowArchived] = useState(false);

  const toggleSet = useCallback((setter: Dispatch<SetStateAction<ReadonlySet<string>>>, id: string) => {
    setter((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const restoreAll = useCallback(() => {
    setArchived(new Set());
    setShowArchived(false);
  }, []);

  /** One place that decides what a given id is marked with, for card and overlay. */
  const marksFor = useCallback(
    (id: string): NoticeMarks => ({
      starred: starred.has(id),
      unread: unread.has(id),
      archived: archived.has(id),
    }),
    [starred, unread, archived],
  );

  const items = useMemo(() => data?.items ?? [], [data]);
  const facets = useMemo(() => data?.facets ?? [], [data]);
  const typeLabel = type ? classificationLabelOf(type) : null;

  // Facets ignore the active `type`, so their sum is the honest "All" count
  // for the current search (the filtered totalCount would understate it).
  const allCount = useMemo(
    () => (facets.length > 0 ? facets.reduce((sum, facet) => sum + (facet.count || 0), 0) : data?.totalCount ?? 0),
    [facets, data],
  );

  // Archiving filters the list, never the data: the same page of notices is
  // shown through a different predicate, so paging and counts stay honest.
  const viewingArchived = showArchived && archived.size > 0;
  const visible = useMemo(
    () => items.filter((notice) => (viewingArchived ? archived.has(notice.id) : !archived.has(notice.id))),
    [items, archived, viewingArchived],
  );

  const heading = search ? `Results for "${search}"` : 'Email notices';
  const countLabel = data
    ? `${data.totalCount} notice${data.totalCount === 1 ? '' : 's'}${typeLabel ? ` - ${typeLabel} only` : ''}`
    : 'Loading email notices...';

  const hasActiveFilter = Boolean(type || search);

  const clearFilters = useCallback(() => {
    setSearchInput('');
    setType('');
  }, []);

  const renderCards = () => {
    if (error && !data) return <ErrorState title="Could not load email notices" message={error.message} onRetry={reload} />;
    if (initialLoading) return <ListSkeleton count={5} label="Loading email notices" />;
    if (items.length === 0) {
      return hasActiveFilter ? (
        <EmptyState
          title="No matching notices"
          description={`Nothing matched${search ? ` "${search}"` : ''}${typeLabel ? ` in ${typeLabel}` : ''}.`}
          action={
            <Button variant="primary" icon="refresh" onClick={clearFilters}>
              Clear filters
            </Button>
          }
        />
      ) : (
        <EmptyState title="No email notices yet" description="Parsed placement emails will appear here." />
      );
    }
    if (visible.length === 0) {
      return viewingArchived ? (
        <EmptyState title="Nothing archived on this page" description="Archived notices from other pages are still archived." />
      ) : (
        <EmptyState
          title="Everything on this page is archived"
          description="Restore them to see the notices again."
          action={<Button variant="primary" icon="inbox" onClick={restoreAll}>Restore all</Button>}
        />
      );
    }

    return visible.map((notice) => (
      <EmailNoticeCard key={notice.id} notice={notice} marks={marksFor(notice.id)} onOpen={openNotice} />
    ));
  };

  return (
    <div className="page email-notices-page">
      {/* ----- Page head ----- */}
      <section className="page-head">
        <div className="page-head__text">
          <p className="page-head__eyebrow">Notices - Parsed from placement emails</p>
          <h1 className="page-head__title">{heading}</h1>
          <p className="page-head__count" aria-live="polite">
            {countLabel}
            {refreshing ? <span className="page-head__refreshing"> Updating...</span> : null}
          </p>
        </div>
      </section>

      {/* The reference's one standing strip: an icon and a sentence, not a
          line of small grey text floating above the list. It states an
          exclusion rule, which is precisely what a reader needs to see BEFORE
          they start hunting for the notices it describes. */}
      <p className="email-notices-page__intro">
        <Icon name="info" size={16} className="email-notices-page__intro-icon" />
        <span>
          Congratulation and final-offer emails are excluded - that data lives in{' '}
          <Link className="email-notices-page__intro-link" to="/placements">
            Company-Wise Placement
          </Link>
          .
        </span>
      </p>

      {error && data ? (
        <p className="email-notices-page__banner" role="alert">
          <span>Refresh failed - showing the previously loaded notices. {error.message}</span>
          <Button variant="soft" size="sm" icon="refresh" onClick={reload}>
            Retry
          </Button>
        </p>
      ) : null}

      <div className={`ews${refreshing ? ' is-refreshing' : ''}`} aria-busy={refreshing || initialLoading || undefined}>
        {/* ----- search strip ----- */}
        <div className="ews__toolbar">
          <SearchField
            value={searchInput}
            onChange={setSearchInput}
            label="Search email notices"
            placeholder="Search subject, company or sender..."
            id="email-notices-search"
          />
          {hasActiveFilter ? (
            <Button variant="ghost" size="sm" icon="x" onClick={clearFilters}>
              Clear
            </Button>
          ) : null}
        </div>

        {/* ----- classification strip: the old 64px rail, laid on its side.
            Same buttons, same counts, same pressed state — a card list has
            no room for a column of icons beside it, but it must not lose
            the one filter that groups these by what kind of mail they are. */}
        <div className="ews__filters" role="group" aria-label="Notices by classification">
          <button
            type="button"
            className={`ews__chip${type === '' ? ' is-on' : ''}`}
            aria-pressed={type === ''}
            onClick={() => setType('')}
          >
            All
            <span className="ews__chip-count">{data ? allCount : null}</span>
          </button>

          {facets.map((facet) => (
            <button
              key={facet.classification}
              type="button"
              className={`ews__chip${type === facet.classification ? ' is-on' : ''}`}
              aria-pressed={type === facet.classification}
              onClick={() => setType((current) => (current === facet.classification ? '' : facet.classification))}
            >
              {classificationLabelOf(facet.classification)}
              <span className="ews__chip-count">{facet.count}</span>
            </button>
          ))}

          {archived.size > 0 ? (
            <>
              <span className="ews__filters-sep" aria-hidden="true" />
              <button
                type="button"
                className={`ews__chip${viewingArchived ? ' is-on' : ''}`}
                aria-pressed={viewingArchived}
                onClick={() => setShowArchived((on) => !on)}
              >
                <Icon name="archive" size={14} />
                {viewingArchived ? `Showing ${archived.size} archived` : `Archived (${archived.size})`}
              </button>
              {viewingArchived ? (
                <button type="button" className="ews__chip ews__chip--plain" onClick={restoreAll}>
                  Restore all
                </button>
              ) : null}
            </>
          ) : null}
        </div>

        {/* ----- the card list ----- */}
        <div className="ews__list">{renderCards()}</div>
      </div>

      {data && data.totalCount > 0 ? (
        <Pagination
          page={page}
          totalPages={data.totalPages}
          pageSize={data.pageSize}
          totalCount={data.totalCount}
          itemCount={items.length}
          disabled={refreshing}
          noun="notice"
          onPageChange={setPage}
          onPageSizeChange={(size) => {
            setPageSize(size);
            setPage(1);
          }}
        />
      ) : null}

      {/* ----- the full email, as an overlay ----- */}
      {selectedId ? (
        <EmailNoticeDialog
          detail={detail}
          loading={detailLoading}
          error={detailError ? detailError.message : null}
          marks={marksFor(selectedId)}
          trigger={openTrigger}
          onClose={closeNotice}
          onRetry={reloadDetail}
          onToggleStar={() => {
            if (detail) toggleSet(setStarred, detail.id);
          }}
          onToggleArchive={() => {
            if (detail) toggleSet(setArchived, detail.id);
          }}
          onToggleUnread={() => {
            if (detail) toggleSet(setUnread, detail.id);
          }}
        />
      ) : null}
    </div>
  );
}
