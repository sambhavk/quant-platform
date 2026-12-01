/**
 * How Compare's three controls name their choices (S-12.8).
 *
 * In `constants/` rather than in the service, because the screen renders the
 * options from them and a select's value comes back as a plain string: the
 * guards below are what turn that string into one of these before it is sent,
 * so an edited URL or a stale option cannot reach the request as a cast.
 */

/** How the x axis is built: calendar dates, or each run's own session number. */
export const ALIGN_DATE = 'date';
export const ALIGN_SESSION_ORDINAL = 'session_ordinal';
export type ComparisonAlign = typeof ALIGN_DATE | typeof ALIGN_SESSION_ORDINAL;

/** Whether a curve is drawn as traded or rebased to 100 at its first session. */
export const NORMALIZE_NONE = 'none';
export const NORMALIZE_INDEX_100 = 'index_100';
export type ComparisonNormalize = typeof NORMALIZE_NONE | typeof NORMALIZE_INDEX_100;

/**
 * Whether the buy-and-hold curves are drawn. A comparison of four runs of one
 * strategy carries four benchmark curves that differ only by what each run
 * started with, and they sit on top of the curves being read: hiding them is
 * a reading of the same comparison and not another request, so it is a view
 * control and nothing is re-fetched.
 */
export const BENCHMARK_SHOWN = 'shown';
export const BENCHMARK_HIDDEN = 'hidden';
export type BenchmarkVisibility = typeof BENCHMARK_SHOWN | typeof BENCHMARK_HIDDEN;

/**
 * What the backend already does when nothing is asked for, named here so the
 * screen can show the selected control without sending a parameter that only
 * repeats the default.
 */
export const DEFAULT_ALIGN: ComparisonAlign = ALIGN_SESSION_ORDINAL;
export const DEFAULT_NORMALIZE: ComparisonNormalize = NORMALIZE_INDEX_100;

export const DEFAULT_BENCHMARK_VISIBILITY: BenchmarkVisibility = BENCHMARK_SHOWN;

const ALIGNS: readonly string[] = [ALIGN_DATE, ALIGN_SESSION_ORDINAL];
const NORMALIZES: readonly string[] = [NORMALIZE_NONE, NORMALIZE_INDEX_100];

export const asComparisonAlign = (value: string): ComparisonAlign =>
  ALIGNS.includes(value) ? (value as ComparisonAlign) : DEFAULT_ALIGN;

export const asComparisonNormalize = (value: string): ComparisonNormalize =>
  NORMALIZES.includes(value) ? (value as ComparisonNormalize) : DEFAULT_NORMALIZE;

const BENCHMARK_VISIBILITIES: readonly string[] = [BENCHMARK_SHOWN, BENCHMARK_HIDDEN];

export const asBenchmarkVisibility = (value: string): BenchmarkVisibility =>
  BENCHMARK_VISIBILITIES.includes(value)
    ? (value as BenchmarkVisibility)
    : DEFAULT_BENCHMARK_VISIBILITY;
