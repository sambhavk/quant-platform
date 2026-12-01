/** The twelve screens of the locked design, as routes (S-12). */
import { ML_TAB_PARAM } from './config';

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

/**
 * Compare reads its runs from the query string, so a caller that already
 * knows which runs it means links straight to the plot rather than sending
 * the reader to the Runs list to pick them again.
 */
export const comparePath = (runIds: readonly number[]): string => {
  const params = new URLSearchParams();
  runIds.forEach((runId) => {
    params.append(RUN_IDS_PARAM, String(runId));
  });
  return `${ROUTES.compare}?${params.toString()}`;
};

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
/**
 * `tab` names the tab the builder opens on. Leaving the gate names the Search
 * tab, because that is where the search being decided was started: returning
 * to the first tab would make Keep searching read as Start again.
 */
export const mlBuilderPath = (strategyId: number, tab?: string) =>
  `/strategies/${String(strategyId)}/ml${tab === undefined ? '' : `?${ML_TAB_PARAM}=${tab}`}`;
export const plotPath = (symbol: string) => `/plot?symbol=${encodeURIComponent(symbol)}`;
