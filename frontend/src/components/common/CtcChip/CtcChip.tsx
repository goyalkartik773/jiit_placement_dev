import { formatINR, formatLpa, isMonthlyStipendPosting, monthlyStipendLabel } from '../../../utils/format';
import { getPackageTier } from '../../../utils/tiers';
import './CtcChip.scss';

interface CtcChipProps {
  /** Annual CTC in INR — exactly the backend's `package` field. */
  package: number | null | undefined;
  /** Fallback text from `packageinfo` when no number exists. */
  packageinfo?: string | null;
  size?: 'sm' | 'md';
  /** Details contexts show the tier word ("High") next to the amount. */
  showTierWord?: boolean;
  /**
   * Job identity — lets the chip honour the verified monthly-stipend
   * postings (see `isMonthlyStipendPosting`). Optional: callers that pass
   * only a figure keep the plain annual-CTC reading.
   */
  company?: string | null;
  jobProfile?: string | null;
}

/**
 * The app's canonical money display: a tier-colored pill so users can
 * compare packages across cards at a glance (fixed 5-tier color coding).
 */
export function CtcChip({
  package: pkg,
  packageinfo,
  size = 'sm',
  showTierWord = false,
  company,
  jobProfile,
}: CtcChipProps) {
  const tier = getPackageTier(pkg);
  const lpa = formatLpa(pkg);
  const inr = formatINR(pkg);

  if (tier.key === 'undisclosed') {
    const fallback = (packageinfo ?? '').trim();
    const text = fallback || 'Package not disclosed';
    return (
      <span className={`ctc-chip ctc-chip--undisclosed ctc-chip--${size}`} title={fallback || 'No package information'}>
        {text}
      </span>
    );
  }

  // Verified stipend postings: the figure is a MONTHLY stipend, so the
  // annual-CTC wording ("1.5 LPA", "per annum") would misstate it. The tier
  // colouring is untouched — only the wording changes.
  const stipendLabel = monthlyStipendLabel(pkg);
  if (stipendLabel && inr && isMonthlyStipendPosting(company, jobProfile)) {
    return (
      <span
        className={`ctc-chip ctc-chip--${tier.key} ctc-chip--${size}`}
        title={`${inr} per month (stipend)`}
      >
        <span className="ctc-chip__amount">{stipendLabel}</span>
        {showTierWord ? <span className="ctc-chip__tier">{tier.label}</span> : null}
      </span>
    );
  }

  return (
    <span
      className={`ctc-chip ctc-chip--${tier.key} ctc-chip--${size}`}
      title={`${inr} per annum · ${tier.range} (${tier.label} tier)`}
    >
      <span className="ctc-chip__amount">₹{lpa}</span>
      {showTierWord ? <span className="ctc-chip__tier">{tier.label}</span> : null}
    </span>
  );
}
