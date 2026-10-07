/**
 * Branch label from an enrollment number.
 *
 * This is a line-for-line TypeScript port of the backend's
 * `fn_branch_from_roll_v1` (backend/SQL/migration_job_placed_students.sql).
 * The Dashboard needs the same answer the Company-Wise feed already prints,
 * and shipping a second, differently-worded branch column would make two
 * screens of one product disagree about what a student studies.
 *
 * The rules, in the SQL's own order — every one of them matters, because the
 * first match wins:
 *
 *   1. blank                -> "Other"
 *   2. any letter in the id -> "JUIT"   (JUIT Solan rolls are not numeric)
 *   3. digits start with 24 -> "MTech"  (the 2024 MTech intake series)
 *   4. 9 digits long        -> "JUIT"   (the nine-digit JUIT series)
 *   5. no digits left       -> "Other"
 *   6. inside a known range -> that branch, else "Other"
 *
 * A roll-less row (the MCA / BCA intake writes none) therefore reads
 * "Other", never a guessed branch.
 */

/** Half-open ranges: `start <= roll < end`, first match wins — as in the SQL. */
const RANGES: readonly (readonly [string, number, number])[] = [
  ['CSE', 22103000, 22104000],
  ['CSE', 9922103000, 9922104000],
  ['ECE', 22102000, 22103000],
  ['ECE', 9922102000, 9922103000],
  ['IT', 22104000, 22105000],
  ['BT', 22101000, 22102000],
  ['Intg. MTech', 21803000, 21804000],
  ['Intg. MTech', 21802000, 21803000],
  ['Intg. MTech', 21801000, 21802000],
  ['CSE', 23103000, 23104000],
  ['CSE', 9923103000, 9923104000],
  ['ECE', 23102000, 23103000],
  ['ECE', 9923102000, 9923103000],
  ['EC-ACT', 23119000, 23120000],
  ['EE-VLSI', 23118000, 23119000],
  ['IT', 23104000, 23105000],
  ['BT', 23101000, 23102000],
  ['Intg. MTech', 22903000, 22904000],
  ['Intg. MTech', 22802000, 22803000],
  ['Intg. MTech', 22801000, 22802000],
  ['Intg. MTech', 22803000, 22804000],
];

/** The branch the enrollment number belongs to, or "Other" when it names none. */
export function branchFromRoll(roll: string | null | undefined): string {
  const raw = (roll ?? '').trim();
  if (!raw) return 'Other';
  if (/[a-z]/i.test(raw)) return 'JUIT';

  const digits = raw.replace(/\D/g, '');
  if (digits.startsWith('24')) return 'MTech';
  if (digits.length === 9) return 'JUIT';
  if (digits === '') return 'Other';

  const value = Number(digits);
  if (!Number.isSafeInteger(value)) return 'Other';

  for (const [label, start, end] of RANGES) {
    if (value >= start && value < end) return label;
  }
  return 'Other';
}
