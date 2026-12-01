/** The twelve screens of the locked design, as routes (S-12). */
export const ROUTES = {
  tickers: '/tickers',
  plot: '/plot',
  indicators: '/indicators',
  indicator: '/indicators/:indicatorKey',
  strategies: '/strategies',
  buildManual: '/strategies/:strategyId/manual',
  buildMl: '/strategies/:strategyId/ml',
  newManual: '/strategies/new/manual',
  newMl: '/strategies/new/ml',
  gate: '/strategies/:strategyId/searches/:searchRunId',
  runs: '/runs',
  run: '/runs/:runId',
  compare: '/compare',
  system: '/system',
} as const;

/** How the Runs list hands its selection to Compare. */
export const RUN_IDS_PARAM = 'run_ids';

export const indicatorPath = (indicatorKey: string) => `/indicators/${indicatorKey}`;
export const runPath = (runId: number) => `/runs/${String(runId)}`;
/**
 * The gate is a step inside one ML strategy version, not a place of its own,
 * so its route is nested under the strategy: confirming needs the strategy
 * and the version, and no endpoint maps a version back to its strategy.
 */
export const gatePath = (strategyId: number, searchRunId: number) =>
  `/strategies/${String(strategyId)}/searches/${String(searchRunId)}`;
export const manualBuilderPath = (strategyId: number) =>
  `/strategies/${String(strategyId)}/manual`;
export const mlBuilderPath = (strategyId: number) => `/strategies/${String(strategyId)}/ml`;
export const plotPath = (symbol: string) => `/plot?symbol=${encodeURIComponent(symbol)}`;
