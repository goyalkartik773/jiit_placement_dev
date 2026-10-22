import { Icon } from '../components/common/Icon/Icon';
import { useSeason } from './SeasonProvider';
import './SeasonLabels.scss';

/**
 * The two labels that make "which season am I looking at?" impossible to miss.
 *
 * A season switch is only trustworthy if the data on screen states which season
 * it belongs to. `SeasonBadge` is the compact chip for a page header;
 * `ArchivedNote` is the one-line banner a placement screen shows when the
 * reader has switched to the read-only 2025–26 archive, so nobody mistakes a
 * frozen snapshot for the live feed.
 *
 * Both read the season from context — there is no second source of truth.
 */

/** Compact chip: "Live · 2026–27" or "Archived · 2025–26". */
export function SeasonBadge({ className }: { className?: string }) {
  const { isHistorical, label, tag } = useSeason();
  return (
    <span
      className={['season-badge', isHistorical ? 'is-archived' : 'is-live', className].filter(Boolean).join(' ')}
      title={isHistorical ? 'Archived season — a read-only snapshot' : 'Current live placement season'}
    >
      <span className="season-badge__dot" aria-hidden="true" />
      <span className="season-badge__tag">{tag}</span>
      <span className="season-badge__sep" aria-hidden="true">
        ·
      </span>
      <span className="season-badge__year">{label}</span>
    </span>
  );
}

/**
 * One-line banner shown above placement data when the reader is on the archive.
 * It states, in plain words, that the numbers are a frozen snapshot — never a
 * live feed — and points back at the live season.
 */
export function ArchivedNote({ onSwitchToLive }: { onSwitchToLive?: () => void }) {
  const { label } = useSeason();
  return (
    <div className="archived-note" role="note">
      <span className="archived-note__badge" aria-hidden="true">
        <Icon name="archive" size={17} />
      </span>
      <p className="archived-note__text">
        <strong>Archived season {label}.</strong> These are the final, frozen placement figures for the{' '}
        {label} batch — a read-only snapshot, not the live feed. New 2026–27 offers do not appear here.
      </p>
      {onSwitchToLive ? (
        <button type="button" className="archived-note__action" onClick={onSwitchToLive}>
          View live season
          <Icon name="zap" size={13} />
        </button>
      ) : null}
    </div>
  );
}
