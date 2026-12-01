/**
 * The words the ticker plot says beyond `COPY.plot` (S-12.1, S-25.2 G-2).
 *
 * A separate module rather than an edit to `copy.ts`, which is shared: the
 * plot screen's sentences, the names of its two axes as a person reads them,
 * and the fetch-plan caption live here so none of them sits in the component.
 */
import { COPY } from './copy';

/** The one timeframe phase 1 draws, as a person reads it. */
const TIMEFRAME_LABEL = 'daily';

export const COPY_PLOT = {
  timeframeLabel: TIMEFRAME_LABEL,
  headTitle: (symbol: string): string => `${symbol} · ${TIMEFRAME_LABEL}`,
  exportBars: 'Bars CSV',
  sessionCount: (sessions: string): string => `${sessions} sessions`,
  chartTitle: (symbol: string, indicatorCount: string): string =>
    `${symbol} with ${indicatorCount} indicators`,
  chartAriaLabel: (
    symbol: string,
    firstDate: string,
    lastDate: string,
    indicatorCount: string,
  ): string =>
    `${symbol} close price from ${firstDate} to ${lastDate} with ${indicatorCount} indicator layers.`,
  layersSubtitle: 'Tick one to draw it',
  layersEmpty: 'No indicator is registered yet, so there is nothing to overlay.',
  paneLabel: {
    price: 'left',
    oscillator: 'right',
  },
  planEmpty: 'No fetch plan has been read for this span yet.',
  planNothingToFetch: (sessions: string): string =>
    `${sessions} sessions · ${COPY.plot.nothingToFetch}`,
  planFetchNeeded: (
    sessions: string,
    missing: string,
    fetchStart: string,
    warmupSessions: string,
  ): string =>
    `${sessions} sessions drawn · ${missing} ${COPY.plot.fetchNeeded}, reaching back to ${fetchStart} to cover ${warmupSessions} sessions of warmup.`,
  noSymbol: 'No ticker chosen yet. Open one on the Tickers screen and plot it.',
  openTicker: 'Open a ticker',
} as const;
