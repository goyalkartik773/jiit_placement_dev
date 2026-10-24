import { useEffect, useState, type ReactNode } from 'react';
import { Button } from '../../common/Button/Button';
import { Icon } from '../../common/Icon/Icon';
import type { EligibilityParams } from '../../../services/eligibilityService';
import {
  DEFAULT_ELIGIBILITY_FILTERS,
  type EligibilityFilters as Filters,
  type JobTypeFilter,
} from '../../../utils/eligibility';
import './EligibilityFilters.scss';

/** Program levels derived from the recorded course names (authoritative set). */
const PROGRAM_OPTIONS: { value: string; label: string }[] = [
  { value: '', label: 'Select program' },
  { value: 'B.Tech', label: 'B.Tech' },
  { value: 'Integrated', label: 'M.Tech (Integrated)' },
  { value: 'MTech', label: 'M.Tech' },
  { value: 'MCA', label: 'MCA' },
];

/**
 * Branch options per program — only disciplines that are actually RECORDED
 * for that program's course rows are offered, so a verdict can only fail on
 * real restrictions. MCA has no branch dimension: the matcher works on the
 * program itself and the form sends course="MCA".
 */
const BRANCHES_BY_PROGRAM: Record<string, { value: string; label: string }[]> = {
  'B.Tech': [
    { value: 'CSE', label: 'CSE' },
    { value: 'ECE', label: 'ECE' },
    { value: 'ECE-CS', label: 'ECE-CS' },
    { value: 'EC-ACT', label: 'EC-ACT' },
    { value: 'EE-VLSI', label: 'EE-VLSI' },
    { value: 'IT', label: 'IT' },
    { value: 'BT', label: 'BT' },
  ],
  Integrated: [
    { value: 'CSE', label: 'CSE' },
    { value: 'ECE', label: 'ECE' },
    { value: 'BT', label: 'Biotechnology (BT)' },
  ],
  MTech: [
    { value: 'CSE', label: 'CSE' },
    { value: 'ECE', label: 'ECE' },
    { value: 'BT', label: 'Biotechnology (BT)' },
    { value: 'AI&DS', label: 'AI & DS' },
    { value: 'R&AI', label: 'R & AI' },
    { value: 'VLSI', label: 'VLSI' },
  ],
  MCA: [],
};

/** Draft profile (sent to the server on Apply) + display filters (instant). */
export interface EligibilityDraft {
  program: string;
  /** Branch code, or the program itself for MCA ("MCA"). */
  course: string;
  /** Raw CGPA text — validated on Apply, never silently coerced. */
  cgpaText: string;
  /** Raw Class X percentage text. */
  classXText: string;
  /** Raw Class XII percentage text. */
  classXIIText: string;
  /** Gap year after Class XII — '' | 'yes' | 'no' (mandatory, profile only). */
  gapYear: '' | 'yes' | 'no';
}

const CGPA_MIN = 0;
const CGPA_MAX = 10;

/** CGPA is MANDATORY: empty is an error, anything else must be 0–10. */
export function validateCgpa(text: string): string | null {
  const trimmed = text.trim();
  if (trimmed === '') return 'CGPA is required.';
  const value = Number(trimmed);
  if (!Number.isFinite(value)) return 'Enter a CGPA between 0 and 10.';
  if (value < CGPA_MIN || value > CGPA_MAX) return 'CGPA must be between 0 and 10.';
  return null;
}

/** Class X / XII percentages are MANDATORY: empty is an error, 0–100 otherwise. */
export function validatePercent(text: string, label: string): string | null {
  const trimmed = text.trim();
  if (trimmed === '') return `${label} percentage is required.`;
  const value = Number(trimmed);
  if (!Number.isFinite(value)) return `Enter ${label} between 0 and 100.`;
  if (value < 0 || value > 100) return `${label} must be between 0 and 100.`;
  return null;
}

/** Every profile field is mandatory — the API rejects an incomplete profile
 *  with a 400, so Apply stays disabled until the draft is complete and valid. */
export function isProfileComplete(draft: EligibilityDraft): boolean {
  return (
    validateCgpa(draft.cgpaText) === null &&
    validatePercent(draft.classXText, 'Class X') === null &&
    validatePercent(draft.classXIIText, 'Class XII') === null &&
    draft.program !== '' &&
    draft.course !== '' &&
    draft.gapYear !== ''
  );
}

/** Validated draft → the mandatory API params (the page only calls this after
 *  isProfileComplete passes). */
export function toEligibilityParams(draft: EligibilityDraft): EligibilityParams {
  return {
    cgpa: Number(draft.cgpaText.trim()),
    course: draft.course,
    program: draft.program,
    classx: Number(draft.classXText.trim()),
    classxii: Number(draft.classXIIText.trim()),
    gapyear: draft.gapYear === 'yes',
  };
}

// ---------------------------------------------------------------------------
//  Decorative field tiles — the icon chip that opens every labelled control.
//
//  Purpose-built glyphs in Feather's stroke language (24 box, 2px, round),
//  drawn inline so the panel ships zero image requests and each chip can take
//  the token pair its tint already guarantees (bg + ink ship together in both
//  themes). Purely decorative: every tile is `aria-hidden` and the label
//  beside it carries the whole meaning.
// ---------------------------------------------------------------------------
type TileGlyph = 'cap' | 'code' | 'chart' | 'percent' | 'clock' | 'funnel';

const TILE_GLYPHS: Record<TileGlyph, ReactNode> = {
  cap: (
    <>
      <path d="M22 10 12 5 2 10l10 5 10-5Z" />
      <path d="M6 12.5V17c0 1.5 2.7 2.8 6 2.8s6-1.3 6-2.8v-4.5" />
      <path d="M22 10v5" />
    </>
  ),
  code: (
    <>
      <path d="m18 16 4-4-4-4" />
      <path d="m6 8-4 4 4 4" />
      <path d="M14.5 4 9.5 20" />
    </>
  ),
  chart: (
    <>
      <path d="M18 20V10" />
      <path d="M12 20V4" />
      <path d="M6 20v-6" />
    </>
  ),
  percent: (
    <>
      <path d="M19 5 5 19" />
      <circle cx="6.5" cy="6.5" r="2.5" />
      <circle cx="17.5" cy="17.5" r="2.5" />
    </>
  ),
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3.5 2" />
    </>
  ),
  funnel: <path d="M22 3H2l8 9.46V19l4 2v-8.54L22 3Z" />,
};

type TileTint = 'accent' | 'indigo' | 'green' | 'teal' | 'violet' | 'amber';

function FieldTile({ glyph, tint }: { glyph: TileGlyph; tint: TileTint }) {
  return (
    <span className={`eligibility-field__tile eligibility-field__tile--${tint}`} aria-hidden="true">
      <svg
        width="15"
        height="15"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        focusable="false"
      >
        {TILE_GLYPHS[glyph]}
      </svg>
    </span>
  );
}

/** The icon chip + label row that heads every profile field. */
function FieldHead({
  glyph,
  tint,
  children,
}: {
  glyph: TileGlyph;
  tint: TileTint;
  children: ReactNode;
}) {
  return (
    <span className="eligibility-field__head">
      <FieldTile glyph={glyph} tint={tint} />
      {children}
    </span>
  );
}

interface EligibilityFiltersProps {
  draft: EligibilityDraft;
  onDraftChange: (patch: Partial<EligibilityDraft>) => void;
  filters: Filters;
  onFiltersChange: (patch: Partial<Filters>) => void;
  onApply: () => void;
  onReset: () => void;
  /** Whether the current display filters differ from the defaults. */
  filtersActive: boolean;
  applying: boolean;
}

export function EligibilityFilters({
  draft,
  onDraftChange,
  filters,
  onFiltersChange,
  onApply,
  onReset,
  filtersActive,
  applying,
}: EligibilityFiltersProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);

  // Keep the advanced group mounted for the whole session once opened so the
  // toggles feel stable; it still defaults closed on first paint.
  useEffect(() => {
    if (filtersActive) setShowAdvanced(true);
  }, [filtersActive]);

  // Inline errors only for fields that already carry text — an untouched empty
  // field shows the required marker instead of a red error before typing.
  const cgpaError = draft.cgpaText !== '' ? validateCgpa(draft.cgpaText) : null;
  const classXError = draft.classXText !== '' ? validatePercent(draft.classXText, 'Class X') : null;
  const classXIIError = draft.classXIIText !== '' ? validatePercent(draft.classXIIText, 'Class XII') : null;

  const complete = isProfileComplete(draft);
  const branchOptions = BRANCHES_BY_PROGRAM[draft.program] ?? [];
  const isMca = draft.program === 'MCA';

  return (
    <div className="eligibility-filters">
      {/* ----- Profile card: the six mandatory inputs for the evaluation ----- */}
      <section className="eligibility-form" aria-labelledby="elig-form-title">
        <div className="eligibility-form__head">
          <h2 className="eligibility-form__title" id="elig-form-title">
            Enter your academic details
          </h2>
          <p className="eligibility-form__sub">
            Program, branch, CGPA, Class X / XII and gap year — every field is read by the server
            evaluator, never guessed.
          </p>
        </div>

        <div className="eligibility-filters__profile">
          <div className="eligibility-field">
            <FieldHead glyph="cap" tint="accent">
              <label className="eligibility-field__label" htmlFor="elig-program">
                Program <span className="eligibility-field__req">*</span>
              </label>
            </FieldHead>
            <select
              id="elig-program"
              className="eligibility-field__select"
              required
              value={draft.program}
              onChange={(event) => {
                const program = event.target.value;
                // A new program resets the branch (branch sets differ per
                // program); MCA carries no branch, so the matcher is sent the
                // program itself as the "course".
                onDraftChange({ program, course: program === 'MCA' ? 'MCA' : '' });
              }}
            >
              {PROGRAM_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          {isMca ? (
            <div className="eligibility-field">
              <FieldHead glyph="code" tint="indigo">
                <span className="eligibility-field__label">Branch</span>
              </FieldHead>
              <p className="eligibility-field__static" aria-label="Branch: not applicable for MCA">
                Not applicable (MCA)
              </p>
            </div>
          ) : (
            <div className="eligibility-field">
              <FieldHead glyph="code" tint="indigo">
                <label className="eligibility-field__label" htmlFor="elig-branch">
                  Branch <span className="eligibility-field__req">*</span>
                </label>
              </FieldHead>
              <select
                id="elig-branch"
                className="eligibility-field__select"
                required
                disabled={draft.program === ''}
                value={draft.course}
                onChange={(event) => onDraftChange({ course: event.target.value })}
              >
                <option value="">{draft.program === '' ? 'Select program first' : 'Select branch'}</option>
                {branchOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className={`eligibility-field${cgpaError ? ' has-error' : ''}`}>
            <FieldHead glyph="chart" tint="green">
              <label className="eligibility-field__label" htmlFor="elig-cgpa">
                CGPA <span className="eligibility-field__req">*</span>
              </label>
            </FieldHead>
            <input
              id="elig-cgpa"
              className="eligibility-field__input"
              type="number"
              inputMode="decimal"
              min={CGPA_MIN}
              max={CGPA_MAX}
              step={0.01}
              placeholder="e.g. 8.2"
              required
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

          <div className={`eligibility-field${classXError ? ' has-error' : ''}`}>
            <FieldHead glyph="percent" tint="teal">
              <label className="eligibility-field__label" htmlFor="elig-classx">
                Class X % <span className="eligibility-field__req">*</span>
              </label>
            </FieldHead>
            <input
              id="elig-classx"
              className="eligibility-field__input"
              type="number"
              inputMode="decimal"
              min={0}
              max={100}
              step={0.01}
              placeholder="e.g. 85"
              required
              value={draft.classXText}
              onChange={(event) => onDraftChange({ classXText: event.target.value })}
              aria-invalid={Boolean(classXError)}
              aria-describedby={classXError ? 'elig-classx-error' : undefined}
            />
            {classXError ? (
              <p className="eligibility-field__error" id="elig-classx-error" role="alert">
                {classXError}
              </p>
            ) : null}
          </div>

          <div className={`eligibility-field${classXIIError ? ' has-error' : ''}`}>
            <FieldHead glyph="percent" tint="violet">
              <label className="eligibility-field__label" htmlFor="elig-classxii">
                Class XII % <span className="eligibility-field__req">*</span>
              </label>
            </FieldHead>
            <input
              id="elig-classxii"
              className="eligibility-field__input"
              type="number"
              inputMode="decimal"
              min={0}
              max={100}
              step={0.01}
              placeholder="e.g. 82"
              required
              value={draft.classXIIText}
              onChange={(event) => onDraftChange({ classXIIText: event.target.value })}
              aria-invalid={Boolean(classXIIError)}
              aria-describedby={classXIIError ? 'elig-classxii-error' : undefined}
            />
            {classXIIError ? (
              <p className="eligibility-field__error" id="elig-classxii-error" role="alert">
                {classXIIError}
              </p>
            ) : null}
          </div>

          <fieldset className="eligibility-field eligibility-field--radios">
            <legend className="eligibility-field__legend">
              <FieldHead glyph="clock" tint="amber">
                <span className="eligibility-field__label">
                  Gap year <span className="eligibility-field__req">*</span>
                </span>
              </FieldHead>
            </legend>
            <div className="eligibility-field__radios">
              <label className="eligibility-radio">
                <input
                  type="radio"
                  name="elig-gapyear"
                  value="yes"
                  checked={draft.gapYear === 'yes'}
                  onChange={() => onDraftChange({ gapYear: 'yes' })}
                />
                <span>Yes</span>
              </label>
              <label className="eligibility-radio">
                <input
                  type="radio"
                  name="elig-gapyear"
                  value="no"
                  checked={draft.gapYear === 'no'}
                  onChange={() => onDraftChange({ gapYear: 'no' })}
                />
                <span>No</span>
              </label>
            </div>
            <p className="eligibility-field__hint">A break year before admission</p>
          </fieldset>

          {!complete ? (
            <p className="eligibility-filters__req-hint">
              <Icon name="info" size={13} /> All six profile fields (*) are required — the evaluator
              only scores a complete profile, so the button below unlocks once every field is valid.
            </p>
          ) : null}

          <div className="eligibility-filters__actions">
            <Button variant="primary" onClick={onApply} disabled={!complete || applying} type="button">
              {applying ? (
                'Checking…'
              ) : (
                <>
                  Check eligibility
                  <Icon name="chevron-right" size={15} />
                </>
              )}
            </Button>
            <Button variant="ghost" onClick={onReset} type="button">
              Reset
            </Button>
          </div>
        </div>
      </section>

      {/* ----- Advanced filters: in-memory refine over the loaded verdicts ----- */}
      <section className="eligibility-adv" aria-labelledby="elig-adv-title">
        <div className="eligibility-adv__head">
          <FieldTile glyph="funnel" tint="accent" />
          <div className="eligibility-adv__titles">
            <h2 className="eligibility-adv__title" id="elig-adv-title">
              Advanced filters
            </h2>
            <p className="eligibility-adv__sub">Refine results by job type and package</p>
          </div>
        </div>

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
          </div>
        ) : null}

        {filtersActive ? (
          <p className="eligibility-filters__active">
            <Icon name="tag" size={13} /> Display filters differ from defaults.
          </p>
        ) : null}
      </section>
    </div>
  );
}

export { DEFAULT_ELIGIBILITY_FILTERS };
