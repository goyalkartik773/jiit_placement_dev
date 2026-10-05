import { useEffect, useRef, useState } from 'react';
import { Button } from '../../common/Button/Button';
import { Icon, type IconName } from '../../common/Icon/Icon';
import { DEFAULT_FILTERS, type JobFilters, type SortKey } from '../../../utils/jobList';
import './JobsToolbar.scss';

/** Id of the region the phone-only Filters trigger expands. */
const GROUPS_ID = 'jobs-filter-groups';

interface JobsToolbarProps {
  searchInput: string;
  onSearchChange: (value: string) => void;
  filters: JobFilters;
  onFiltersChange: (patch: Partial<JobFilters>) => void;
  onClearFilters: () => void;
  filtersActive: boolean;
  /** Refinement controls only apply when the complete result set is loaded. */
  refineAvailable: boolean;
  options: { locations: string[]; statuses: string[]; categories: string[] };
}

type FilterKey = 'location' | 'status' | 'category' | 'sort';
type FilterTone = 'accent' | 'green' | 'red';

interface FilterOption {
  value: string;
  label: string;
}

/**
 * Colour follows the MEANING of the selection, never its position:
 * status "Active" is the positive/eligible case (green), any other status is
 * restrictive (red), every other selection is the neutral primary choice
 * (accent). Unselected options of a group are all identical neutral gray.
 */
function toneFor(key: FilterKey, value: string): FilterTone {
  if (key === 'status' && value) return value.toLowerCase() === 'active' ? 'green' : 'red';
  return 'accent';
}

interface FilterGroupProps {
  group: FilterKey;
  label: string;
  icon: IconName;
  options: FilterOption[];
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
}

/**
 * One filter group in the single toolbar row.
 *
 * Every group is a select with an icon; on desktop there is no visible
 * caption. They used to be
 * pill buttons whenever a group had five options or fewer, then carried an
 * uppercase "LOCATION"-style label beside the control — which cost ~60px per
 * group and put Sort on a second row. The label was redundant: each select's
 * own option text already names the dimension ("All locations", "All
 * statuses"), so the icon carries the group and the select carries the value.
 * The only group whose options don't name their dimension is Sort, which is
 * why it keeps the `sort` glyph. `aria-label` still names every control.
 *
 * Same meaning-based tint on the selected state
 * (`jobs-toolbar__select--{tone}`); wrapping only when the viewport genuinely
 * cannot hold search, four filters and Clear.
 *
 * The visible `__group-label` caption exists for the PHONE sheet only — on
 * desktop it is `display: none`, because there the select's own option text
 * already names the dimension (see above).
 */
function FilterGroup({ group, label, icon, options, value, disabled, onChange }: FilterGroupProps) {
  return (
    <div className="jobs-toolbar__group">
      <span className="jobs-toolbar__group-icon" aria-hidden="true">
        <Icon name={icon} size={15} />
      </span>

      <span className="jobs-toolbar__group-label">{label}</span>

      <span className={`jobs-toolbar__select jobs-toolbar__select--${toneFor(group, value)}`}>
        <select
          aria-label={label}
          title={label}
          value={value}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value)}
        >
          {options.map((option) => (
            <option key={option.value || 'all'} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </span>
    </div>
  );
}

/** Search (server-side) + refinement controls (client-side over the full set). */
export function JobsToolbar({
  searchInput,
  onSearchChange,
  filters,
  onFiltersChange,
  onClearFilters,
  filtersActive,
  refineAvailable,
  options,
}: JobsToolbarProps) {
  const locationOptions: FilterOption[] = [
    { value: '', label: 'All locations' },
    ...options.locations.map((location) => ({ value: location, label: location })),
  ];
  const statusOptions: FilterOption[] = [
    { value: '', label: 'All statuses' },
    ...options.statuses.map((status) => ({ value: status, label: status })),
  ];
  const categoryOptions: FilterOption[] = [
    { value: '', label: 'All categories' },
    ...options.categories.map((category) => ({ value: category, label: category })),
  ];
  const sortOptions: FilterOption[] = [
    { value: 'newest', label: 'Newest first' },
    { value: 'oldest', label: 'Oldest first' },
    { value: 'title-asc', label: 'Title A–Z' },
    { value: 'package-desc', label: 'Package: high to low' },
  ];

  // Phone-only disclosure. The option groups never move — they are the SAME
  // four <select>s with the same value/onChange; only where they are shown
  // changes (inline row on desktop, bottom sheet under 640px).
  const [filtersOpen, setFiltersOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const wasOpen = useRef(false);

  // Count read off the CURRENT values (same rule as hasActiveFilters), so the
  // trigger can say "Filters · 3" without a number ever being hardcoded.
  const activeCount =
    [filters.location, filters.status, filters.category].filter(Boolean).length +
    (filters.sort !== DEFAULT_FILTERS.sort ? 1 : 0);

  // The sheet is modal on the phone — a scrim is painted over the list — so
  // focus has to follow it there and come back to the trigger on the way out.
  // Otherwise a keyboard reader opens Filters, Tab walks the page they can no
  // longer see, and closing leaves focus nowhere.
  useEffect(() => {
    if (filtersOpen) {
      wasOpen.current = true;
      panelRef.current?.focus();
      return;
    }
    if (!wasOpen.current) return;
    wasOpen.current = false;
    triggerRef.current?.focus();
  }, [filtersOpen]);

  // Escape is the phone sheet's second way out; Close is the first. Tab is
  // the third thing that can go wrong: the scrim blocks the pointer but not
  // the keyboard, so the cycle is held inside the sheet while it is open.
  useEffect(() => {
    if (!filtersOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setFiltersOpen(false);
        return;
      }
      if (event.key !== 'Tab') return;
      const root = panelRef.current;
      if (!root || !window.matchMedia('(max-width: 639px)').matches) return;
      const stops = Array.from(
        root.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), select:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ).filter((el) => el.getClientRects().length > 0);
      if (stops.length === 0) {
        event.preventDefault();
        return;
      }
      const first = stops[0];
      const last = stops[stops.length - 1];
      const active = document.activeElement as HTMLElement | null;
      const inside = !!active && root.contains(active);
      if (event.shiftKey) {
        if (!inside || active === first || active === root) {
          event.preventDefault();
          last.focus();
        }
      } else if (!inside || active === last) {
        event.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [filtersOpen]);

  return (
    <section className="jobs-toolbar" aria-label="Search and filter jobs">
      <div className="jobs-toolbar__field">
        <span className="jobs-toolbar__search-icon" aria-hidden="true">
          <Icon name="search" size={17} />
        </span>
        <input
          type="search"
          value={searchInput}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder="Search job title or company…"
          aria-label="Search jobs by title or company"
        />
        {searchInput ? (
          <button type="button" className="jobs-toolbar__clear" onClick={() => onSearchChange('')} aria-label="Clear search">
            <Icon name="x" size={14} />
          </button>
        ) : null}
      </div>

      {/* Phone: one trigger instead of four inline selects (hidden ≥640px) */}
      <button
        type="button"
        ref={triggerRef}
        className={`jobs-toolbar__trigger${filtersOpen ? ' is-open' : ''}`}
        aria-expanded={filtersOpen}
        aria-controls={GROUPS_ID}
        onClick={() => setFiltersOpen((open) => !open)}
      >
        <span className="jobs-toolbar__trigger-label">Filters</span>
        {activeCount > 0 ? <span className="jobs-toolbar__trigger-count">{activeCount}</span> : null}
        <span className="jobs-toolbar__trigger-chevron" aria-hidden="true">
          <Icon name="chevron-down" size={16} />
        </span>
      </button>

      {filtersOpen ? (
        <div className="jobs-toolbar__scrim" onClick={() => setFiltersOpen(false)} aria-hidden="true" />
      ) : null}

      {/* `display: contents` on desktop: the four groups + Clear stay exactly
          where they were in the toolbar row. On the phone the same element is
          the bottom sheet, so it also becomes the modal: `tabIndex={-1}` is
          what lets the open effect park focus on it (a div is not a tab stop,
          it is just where focus lives while the sheet is up). */}
      <div
        ref={panelRef}
        tabIndex={-1}
        role={filtersOpen ? 'dialog' : undefined}
        aria-modal={filtersOpen || undefined}
        aria-label={filtersOpen ? 'Filters' : undefined}
        className={`jobs-toolbar__groups${filtersOpen ? ' is-open' : ''}`}
        id={GROUPS_ID}
      >
        <div className="jobs-toolbar__sheet-head">
          <span className="jobs-toolbar__sheet-title">Filters</span>
          <button
            type="button"
            className="jobs-toolbar__sheet-close"
            onClick={() => setFiltersOpen(false)}
            aria-label="Close filters"
          >
            <Icon name="x" size={18} />
          </button>
        </div>

        <FilterGroup
          group="location"
          label="Location"
          icon="pin"
          options={locationOptions}
          value={filters.location}
          disabled={!refineAvailable}
          onChange={(value) => onFiltersChange({ location: value })}
        />

        <FilterGroup
          group="status"
          label="Status"
          icon="check-circle"
          options={statusOptions}
          value={filters.status}
          disabled={!refineAvailable}
          onChange={(value) => onFiltersChange({ status: value })}
        />

        <FilterGroup
          group="category"
          label="Category"
          icon="tag"
          options={categoryOptions}
          value={filters.category}
          disabled={!refineAvailable}
          onChange={(value) => onFiltersChange({ category: value })}
        />

        <FilterGroup
          group="sort"
          label="Sort"
          icon="sort"
          options={sortOptions}
          value={filters.sort}
          disabled={!refineAvailable}
          onChange={(value) => onFiltersChange({ sort: value as SortKey })}
        />

        <div className="jobs-toolbar__sheet-foot">
          {filtersActive ? (
            <Button variant="ghost" size="sm" icon="x" onClick={onClearFilters} className="jobs-toolbar__clear-filters">
              <span className="jobs-toolbar__clear-wide">Clear</span>
              <span className="jobs-toolbar__clear-compact">Clear all</span>
            </Button>
          ) : null}
        </div>
      </div>
    </section>
  );
}
