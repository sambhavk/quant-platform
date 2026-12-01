/**
 * How Compare's two controls name their choices (S-12.8).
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
 * What the backend already does when nothing is asked for, named here so the
 * screen can show the selected control without sending a parameter that only
 * repeats the default.
 */
export const DEFAULT_ALIGN: ComparisonAlign = ALIGN_SESSION_ORDINAL;
export const DEFAULT_NORMALIZE: ComparisonNormalize = NORMALIZE_INDEX_100;

const ALIGNS: readonly string[] = [ALIGN_DATE, ALIGN_SESSION_ORDINAL];
const NORMALIZES: readonly string[] = [NORMALIZE_NONE, NORMALIZE_INDEX_100];

export const asComparisonAlign = (value: string): ComparisonAlign =>
  ALIGNS.includes(value) ? (value as ComparisonAlign) : DEFAULT_ALIGN;

export const asComparisonNormalize = (value: string): ComparisonNormalize =>
  NORMALIZES.includes(value) ? (value as ComparisonNormalize) : DEFAULT_NORMALIZE;
