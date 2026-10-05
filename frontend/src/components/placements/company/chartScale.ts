/**
 * Integer step scale for count charts.
 *
 * `niceCeil()` (the Analytics line/area charts) is happy to return a domain
 * like 1 with ticks 0 / 0.25 / 0.5 — correct for packages, nonsense for a
 * head-count, where "0.25 students" is not a thing that can be drawn. This
 * rounds the step UP to a whole number and walks it, so every tick and every
 * axis label is an integer the data could actually contain.
 */
export interface CountScale {
  max: number;
  ticks: number[];
}

export function countScale(maxValue: number, stepCount = 4): CountScale {
  if (!Number.isFinite(maxValue) || maxValue <= 0) return { max: 1, ticks: [0, 1] };

  const rough = maxValue / stepCount;
  const magnitude = Math.pow(10, Math.floor(Math.log10(rough)));
  const normalised = rough / magnitude;
  const step =
    (normalised <= 1 ? 1 : normalised <= 2 ? 2 : normalised <= 2.5 ? 2.5 : normalised <= 5 ? 5 : 10) * magnitude;

  const tick = Math.max(1, Math.ceil(step));
  const ticks: number[] = [];
  let value = 0;
  // Walk past the largest value so the top grid line always sits ABOVE the
  // tallest bar — a bar touching the ceiling reads as clipped.
  while (value < maxValue) {
    ticks.push(value);
    value += tick;
  }
  ticks.push(value);
  return { max: value, ticks };
}

/**
 * Which axis labels to print when a chart has far more buckets than it has
 * room for labels. Stride 1 keeps every label; otherwise every n-th one.
 */
export function labelStride(count: number, maxLabels: number): number {
  if (count <= maxLabels || maxLabels <= 0) return 1;
  return Math.ceil(count / maxLabels);
}
