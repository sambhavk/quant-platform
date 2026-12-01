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
    `${symbol} daily candles and volume from ${firstDate} to ${lastDate}, with ${indicatorCount} indicator layers in stacked panes. The same figures are in the table beside this chart.`,
  layersSubtitle: 'Tick one to draw it',
  /**
   * The crosshair readout's own labels. One letter each, as every price
   * terminal writes them, because the row sits inside the pane and a word
   * per figure would cover the candles it describes.
   */
  readout: {
    open: 'O',
    high: 'H',
    low: 'L',
    close: 'C',
    volume: 'Vol',
  },
  volumeTitle: 'Volume',
  sessionColumn: 'Session',
  layersEmpty: 'No indicator is registered yet, so there is nothing to overlay.',
  /** Where ticking a layer draws it: over the candles, or in a pane of its own. */
  paneLabel: {
    price: 'on price',
    oscillator: 'own pane',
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
