import './BrandMark.scss';

interface BrandMarkProps {
  /** 40 = sidebar rail, 30 = mobile bar, 24 = compact/nav-in-header. */
  size?: 'sm' | 'md' | 'lg';
}

/**
 * The JIIT Placement product mark: a single geometric "JP" monogram.
 *
 * One vertical stroke does three jobs at once — it is the spine of the P,
 * it is the descender of the J, and it is the line the two letters are
 * hung off. The bowl sits on its upper right, the hook leaves its foot to
 * the left, so J and P are not two glyphs sat next to each other but one
 * mark read two ways. Nothing else is drawn: no counters, no serifs, no
 * decoration, so it survives at 24px and at favicon size.
 *
 * Set as strokes rather than type so it is never dependent on the font
 * being loaded or present — the shape is the identity, not the letters.
 *
 * Decorative by design: the product name is printed in full beside it, so
 * it is hidden from assistive tech rather than double-announced.
 */
export function BrandMark({ size = 'lg' }: BrandMarkProps) {
  return (
    <span className={`brand-mark brand-mark--${size}`} aria-hidden="true">
      <svg
        className="brand-mark__glyph"
        viewBox="0 0 32 32"
        fill="none"
        focusable="false"
      >
        {/* Orbit ring */}
        <ellipse
          cx="16"
          cy="16"
          rx="13.5"
          ry="5.2"
          transform="rotate(-46 16 16)"
          stroke="currentColor"
          strokeWidth={2}
        />
        {/* Central Planet hemisphere */}
        <path
          d="M 12.6 22.2 A 6.6 6.6 0 0 1 20.8 11.8 Z"
          fill="currentColor"
        />
        {/* Satellite */}
        <circle
          cx="20.4"
          cy="21.4"
          r="2.6"
          fill="currentColor"
        />
      </svg>
    </span>
  );
}
