import { useEffect, useState } from 'react';
import { Button } from '../../common/Button/Button';
import { Icon } from '../../common/Icon/Icon';
import type { EligibilityParams } from '../../../services/eligibilityService';
import {
  DEFAULT_ELIGIBILITY_FILTERS,
  type DriveStatusFilter,
  type EligibilityFilters as Filters,
  type JobTypeFilter,
} from '../../../utils/eligibility';
import './EligibilityFilters.scss';

/** Canonical JIIT branches — exactly the codes the course matcher recognises.
 *  Sourced from the recorded `coursename` data; no branch name is invented. */
const BRANCH_OPTIONS: { value: string; label: string }[] = [
  { value: '', label: 'All branches' },
  { value: 'CSE', label: 'CSE' },
  { value: 'ECE', label: 'ECE' },
  { value: 'ECE-CS', label: 'ECE-CS' },
  { value: 'EC-ACT', label: 'EC-ACT' },
  { value: 'EE-VLSI', label: 'EE-VLSI' },
  { value: 'IT', label: 'IT' },
  { value: 'BT', label: 'BT' },
];

/** Program levels derived from the recorded course names (authoritative set). */
const PROGRAM_OPTIONS: { value: string; label: string }[] = [
  { value: '', label: 'Any program' },
  { value: 'B.Tech', label: 'B.Tech' },
  { value: 'Integrated', label: 'M.Tech (Integrated)' },
  { value: 'MTech', label: 'M.Tech' },
  { value: 'MCA', label: 'MCA' },
];

/** Draft profile (goes to the server on Apply) + display filters (instant). */
export interface EligibilityDraft extends EligibilityParams {
  /** Raw CGPA text — validated on Apply, never silently coerced. */
  cgpaText: string;
}

interface EligibilityFiltersProps {
  draft: EligibilityDraft;
  onDraftChange: (patch: Partial<EligibilityDraft>) => void;
  filters: Filters;
  onFiltersChange: (patch: Partial<Filters>) => void;
  onApply: () => void;
  onReset: () => void;
  /** Validation message for the CGPA field (set on a failed Apply). */
  cgpaError: string | null;
  /** Whether the current display filters differ from the defaults. */
  filtersActive: boolean;
  applying: boolean;
}

const CGPA_MIN = 0;
const CGPA_MAX = 10;

/**
 * Validates the CGPA field. Returns an error string, or null when acceptable
 * (empty = "not provided" is allowed; anything else must be a number in range).
 * Never coerces silently — `Number(' ')` would be 0, so trim first and reject.
 */
export function validateCgpa(text: string): string | null {
  const trimmed = text.trim();
  if (trimmed === '') return null;
  const value = Number(trimmed);
  if (!Number.isFinite(value)) return 'Enter a CGPA between 0 and 10.';
  if (value < CGPA_MIN || value > CGPA_MAX) return 'CGPA must be between 0 and 10.';
  return null;
}

export function EligibilityFilters({
  draft,
  onDraftChange,
  filters,
  onFiltersChange,
  onApply,
  onReset,
  cgpaError,
  filtersActive,
  applying,
}: EligibilityFiltersProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);

  // Keep the advanced group mounted for the whole session once opened so the
  // toggles feel stable; it still defaults closed on first paint.
  useEffect(() => {
    if (filtersActive) setShowAdvanced(true);
  }, [filtersActive]);

  return (
    <div className="eligibility-filters" role="region" aria-label="Eligibility filters">
      {/* ----- Profile row: the inputs that require a server evaluation ----- */}
      <div className="eligibility-filters__profile">
        <div className={`eligibility-field${cgpaError ? ' has-error' : ''}`}>
          <label className="eligibility-field__label" htmlFor="elig-cgpa">
            Your CGPA
          </label>
          <input
            id="elig-cgpa"
            className="eligibility-field__input"
            type="number"
            inputMode="decimal"
            min={CGPA_MIN}
            max={CGPA_MAX}
            step={0.1}
            placeholder="e.g. 8.2"
            value={draft.cgpaText}
            onChange={(event) => onDraftChange({ cgpaText: event.target.value })}
            aria-invalid={Boolean(cgpaError)}
            aria-describedby={cgpaError ? 'elig-cgpa-error' : 'elig-cgpa-hint'}
          />
          {cgpaError ? (
            <p className="eligibility-field__error" id="elig-cgpa-error" role="alert">
              {cgpaError}
            </p>
          ) : (
            <p className="eligibility-field__hint" id="elig-cgpa-hint">
              0–10 scale
            </p>
          )}
        </div>

        <div className="eligibility-field">
          <label className="eligibility-field__label" htmlFor="elig-branch">
            Branch
          </label>
          <select
            id="elig-branch"
            className="eligibility-field__select"
            value={draft.course ?? ''}
            onChange={(event) => onDraftChange({ course: event.target.value || null })}
          >
            {BRANCH_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="eligibility-field">
          <label className="eligibility-field__label" htmlFor="elig-program">
            Program
          </label>
          <select
            id="elig-program"
            className="eligibility-field__select"
            value={draft.program ?? ''}
            onChange={(event) => onDraftChange({ program: event.target.value || null })}
          >
            {PROGRAM_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="eligibility-filters__actions">
          <Button variant="primary" onClick={onApply} disabled={applying} type="button">
            {applying ? 'Applying…' : 'Apply'}
          </Button>
          <Button variant="ghost" onClick={onReset} type="button">
            Reset
          </Button>
        </div>
      </div>

      {/* ----- Display row: filters that run over the already-loaded verdicts ----- */}
      <div className="eligibility-filters__display">
        <div className="eligibility-field">
          <label className="eligibility-field__label" htmlFor="elig-jobtype">
            Job type
          </label>
          <select
            id="elig-jobtype"
            className="eligibility-field__select"
            value={filters.jobType}
            onChange={(event) => onFiltersChange({ jobType: event.target.value as JobTypeFilter })}
          >
            <option value="all">All</option>
            <option value="full-time">Full-time</option>
            <option value="internship">Internship</option>
          </select>
        </div>

        <div className="eligibility-field">
          <label className="eligibility-field__label" htmlFor="elig-status">
            Drive status
          </label>
          <select
            id="elig-status"
            className="eligibility-field__select"
            value={filters.status}
            onChange={(event) => onFiltersChange({ status: event.target.value as DriveStatusFilter })}
          >
            <option value="all">All</option>
            <option value="active">Open</option>
            <option value="closed">Closed</option>
          </select>
        </div>

        <div className="eligibility-field eligibility-field--pair">
          <span className="eligibility-field__label">Package (LPA)</span>
          <div className="eligibility-field__pair">
            <input
              className="eligibility-field__input"
              type="number"
              inputMode="decimal"
              min={0}
              step={0.5}
              placeholder="Min"
              aria-label="Minimum package in LPA"
              value={filters.minPackage === null ? '' : filters.minPackage / 100000}
              onChange={(event) => {
                const raw = event.target.value.trim();
                if (raw === '') return onFiltersChange({ minPackage: null });
                const value = Number(raw);
                if (Number.isFinite(value) && value >= 0) onFiltersChange({ minPackage: value * 100000 });
              }}
            />
            <span className="eligibility-field__dash" aria-hidden="true">
              –
            </span>
            <input
              className="eligibility-field__input"
              type="number"
              inputMode="decimal"
              min={0}
              step={0.5}
              placeholder="Max"
              aria-label="Maximum package in LPA"
              value={filters.maxPackage === null ? '' : filters.maxPackage / 100000}
              onChange={(event) => {
                const raw = event.target.value.trim();
                if (raw === '') return onFiltersChange({ maxPackage: null });
                const value = Number(raw);
                if (Number.isFinite(value) && value >= 0) onFiltersChange({ maxPackage: value * 100000 });
              }}
            />
          </div>
        </div>

        <button
          type="button"
          className="eligibility-filters__more"
          aria-expanded={showAdvanced}
          onClick={() => setShowAdvanced((open) => !open)}
        >
          <Icon name="chevron-down" size={15} className={showAdvanced ? 'is-open' : undefined} />
          More filters
        </button>
      </div>

      {/* ----- Advanced toggles ----- */}
      {showAdvanced ? (
        <div className="eligibility-filters__advanced">
          <label className="eligibility-toggle">
            <input
              type="checkbox"
              checked={filters.includeNoCutoff}
              onChange={(event) => onFiltersChange({ includeNoCutoff: event.target.checked })}
            />
            <span>Include jobs with no recorded CGPA cutoff</span>
          </label>
          <label className="eligibility-toggle">
            <input
              type="checkbox"
              checked={filters.verifiedOnly}
              onChange={(event) => onFiltersChange({ verifiedOnly: event.target.checked })}
            />
            <span>Show only fully verified verdicts</span>
          </label>
        </div>
      ) : null}

      {filtersActive ? (
        <p className="eligibility-filters__active">
          <Icon name="tag" size={13} /> Display filters differ from defaults.
        </p>
      ) : null}
    </div>
  );
}

export { DEFAULT_ELIGIBILITY_FILTERS };
