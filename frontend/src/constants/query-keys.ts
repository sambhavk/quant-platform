/**
 * The cache keys every read is stored under (S-12).
 *
 * They live together because a write has to invalidate reads it does not own:
 * deleting a ticker's bars makes the ticker list, the bar series and the fetch
 * plan all wrong, and a key written as a literal in two files is a stale
 * screen waiting to happen.
 */
export const QUERY_KEYS = {
  symbols: 'symbols',
  bars: 'bars',
  barFetchPlan: 'bar-fetch-plan',
  barStorage: 'bar-storage',
  indicatorFrame: 'indicator-frame',
} as const;
