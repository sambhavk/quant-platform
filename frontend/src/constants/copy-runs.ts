/**
 * The two run screens' words and vocabulary.
 *
 * `copy.ts` already holds `COPY.runs` and `COPY.run`; this file adds the rest
 * and is imported beside it. It also holds the run vocabulary these screens
 * share - the period names, the metric keys, the sort keys, the export
 * datasets and the job statuses - because the Runs list, the Run detail and
 * the metric grid must all name a period or a metric the same way, and the
 * one place both can read is `constants/`.
 */

import { MISSING_VALUE } from './formats';

const NO_DELAY = 0;
const ONE_SESSION_DELAY = 1;

/** The periods a run can cover, as the backend writes them. */
export const RUN_PERIOD = {
  training: 'training',
  validation: 'validation',
  test: 'test',
} as const;

/** The metric keys promoted to columns, which are also the sortable ones. */
export const METRIC_KEY = {
  cumulativeReturn: 'cumulative_return',
  averageDailyReturn: 'average_daily_return',
  stdDailyReturn: 'std_daily_return',
  sharpeRatio: 'sharpe_ratio',
  maximumDrawdown: 'maximum_drawdown',
  finalValue: 'final_value',
  exposure: 'exposure',
  turnover: 'turnover',
  hitRate: 'hit_rate',
} as const;

/** `order_by` on the run list: a promoted metric, or recency. */
export const RUN_ORDER_KEY = {
  ...METRIC_KEY,
  createdAt: 'created_at',
} as const;

export const DEFAULT_RUN_ORDER_KEY = RUN_ORDER_KEY.sharpeRatio;

/** The datasets `GET /runs/{id}/export` will write, and its one format. */
export const EXPORT_DATASET = {
  equityCurve: 'equity_curve',
  trades: 'trades',
  metrics: 'metrics',
} as const;

export const EXPORT_FORMAT_CSV = 'csv';

/** The one `status` `DELETE /jobs` accepts. */
export const JOB_CLEAR_STATUS_TERMINAL = 'terminal';

/** The sides a fill can be, as the backend writes them. */
export const TRADE_SIDE = {
  buy: 'buy',
  sell: 'sell',
} as const;

/** The key `cost_breakdown` records market impact under. */
export const COST_COMPONENT_IMPACT = 'impact';

/**
 * A strategy and the version a run used, as every screen writes it.
 *
 * A run whose version the list does not carry prints the name alone: `v0` is a
 * version that does not exist, and the three screens that name a run must not
 * disagree about that.
 */
const versionedName = (
  strategyName: string | null | undefined,
  versionNumber: number | null | undefined,
  fallbackName: string = MISSING_VALUE,
): string => {
  const name = strategyName ?? fallbackName;
  return versionNumber === null || versionNumber === undefined
    ? name
    : `${name} v${String(versionNumber)}`;
};

export const COPY_RUNS = {
  versionedName,
  list: {
    strategyFilterLabel: 'Strategy',
    allStrategies: 'All strategies',
    periodFilterLabel: 'Period',
    anyPeriod: 'Any period',
    sortLabel: 'Sort by',
    /**
     * Compare takes at most four runs and a page holds fifty, so there is no
     * select-all to offer: the header cell clears the selection instead.
     */
    clearSelection: 'Clear',
    clearSelectionLabel: (selectedCount: number): string =>
      `Clear the ${String(selectedCount)} selected runs`,
    selectRowLabel: (runId: number) => `Select run ${String(runId)}`,
    runColumn: 'Run',
    caption: 'Final value and starting cash in the run currency.',
    countLabel: (total: number) => `${String(total)} runs`,
    pageLabel: (shown: number, total: number) =>
      `${String(shown)} of ${String(total)} runs shown`,
    sortedHint: (label: string) => `${label}, high to low`,
    unsortableNote: 'Only a metric with a column of its own can be sorted on.',
    compareHint: (count: number, maximum: number) =>
      `${String(count)} of ${String(maximum)} selected.`,
    compareTooMany: (maximum: number) => `Compare takes at most ${String(maximum)} runs.`,
    compareTooFew: 'Pick at least two runs to compare them.',
    /**
     * The builders compare without a selection, so the button has to say
     * which runs it will plot: the ones at the top of the table it sits
     * under, in the order that table already shows.
     */
    compareTopHint: (count: number) =>
      `Plots the ${String(count)} runs at the top of this table, on one pane.`,
    compareNeedsTwo:
      'Two runs of this strategy are needed before they can be plotted together.',
    newRunHint: 'A run is always submitted from a strategy, so New run asks which one first.',
  },
  periodLabel: {
    [RUN_PERIOD.training]: 'Training period',
    [RUN_PERIOD.validation]: 'Validation period',
    [RUN_PERIOD.test]: 'Test period',
  } as Record<string, string>,
  metricLabel: {
    [METRIC_KEY.cumulativeReturn]: 'Cumulative return',
    [METRIC_KEY.averageDailyReturn]: 'Average daily return',
    [METRIC_KEY.stdDailyReturn]: 'Std daily return',
    [METRIC_KEY.sharpeRatio]: 'Sharpe ratio',
    [METRIC_KEY.maximumDrawdown]: 'Maximum drawdown',
    [METRIC_KEY.finalValue]: 'Final value',
    [METRIC_KEY.exposure]: 'Time in market',
    [METRIC_KEY.turnover]: 'Turnover',
    [METRIC_KEY.hitRate]: 'Hit rate',
  } as Record<string, string>,
  orderLabel: {
    [RUN_ORDER_KEY.sharpeRatio]: 'Sharpe ratio',
    [RUN_ORDER_KEY.cumulativeReturn]: 'Cumulative return',
    [RUN_ORDER_KEY.maximumDrawdown]: 'Maximum drawdown',
    [RUN_ORDER_KEY.averageDailyReturn]: 'Average daily return',
    [RUN_ORDER_KEY.stdDailyReturn]: 'Std daily return',
    [RUN_ORDER_KEY.finalValue]: 'Final value',
    [RUN_ORDER_KEY.createdAt]: 'Newest first',
  } as Record<string, string>,
  detail: {
    title: (runId: number) => `Run ${String(runId)}`,
    crumb: (runId: number) => `Runs / ${String(runId)}`,
    notFound: 'No run with that number.',
    reRun: 'Re-run',
    reRunHint:
      'Re-runs the same version over the same window, with the same seed and the same cost settings. The position sizer parameters are not kept on a run, so the sizer runs on its current defaults.',
    addToCompare: 'Compare with other runs',
    tabsLabel: 'Run sections',
    metricColumn: 'Metric',
    sampleNote: (sample: string) => `These are ${sample} figures.`,
    unfittedNote: 'A manual rule set is fitted on nothing, so no window of it is held out.',
    headlineTitle: (sample: string | null) =>
      sample === null ? 'Headline figures' : `Headline figures, ${sample}`,
    metricsTitle: 'Metrics',
    metricsSubtitle: 'The strategy beside the benchmark it was measured against',
    metricsCaption: 'A benchmark figure is the same metric on the buy-and-hold position.',
    /**
     * Why a cell has no figure. Two sentences, because the two absences are
     * not the same thing: one metric was never measured for this run, the
     * other cannot be measured for a benchmark at all, and a reader who was
     * told only "no data" would go looking for a bug in the second case.
     */
    metricAbsentForRun:
      'Not measured. A metric added after this run was stored is not filled in backwards, and a metric can also be undefined for what the run did: a hit rate needs a closed round trip, a turnover needs a non-zero mean equity.',
    metricAbsentForBenchmark:
      'Not measurable on the benchmark. Buy and hold holds throughout and places no trade of its own, so time in market, turnover and hit rate would have no meaning for it.',
    equityTitle: 'Portfolio value',
    equitySubtitle: 'Strategy against buy and hold, with the drawdown on the right axis',
    portfolioSeries: 'Strategy',
    benchmarkSeries: 'Buy and hold',
    drawdownSeries: 'Drawdown',
    valueAxis: 'Portfolio value',
    drawdownAxis: 'Drawdown',
    equityEmpty: 'This run recorded no equity curve.',
    equityAriaLabel: (start: string, end: string) =>
      `Portfolio value and the buy-and-hold benchmark from ${start} to ${end}, with the drawdown on the right axis.`,
    tradesTitle: 'Trades',
    /**
     * How many fills, and how long after its signal each one landed. The delay
     * is the run's own frozen `execution_delay_sessions`, never a sentence
     * that assumes one: a run frozen with a delay of two would be contradicted
     * by its own Configuration tab.
     */
    tradesSubtitle: (count: number, delaySessions: number | null): string => {
      const fills = `${String(count)} fills`;
      if (delaySessions === null) return fills;
      if (delaySessions === NO_DELAY)
        return `${fills} · each one lands on its signal's session`;
      if (delaySessions === ONE_SESSION_DELAY) {
        return `${fills} · each one lands on the session after its signal`;
      }
      return `${fills} · each one lands ${String(delaySessions)} sessions after its signal`;
    },
    tradesEmpty: 'This run placed no trade.',
    tradesCaption:
      'Costs and impact in the run currency, from the cost model in Configuration.',
    tradeColumns: {
      session: 'Session',
      side: 'Side',
      shares: 'Shares',
      price: 'Price',
      cost: 'Cost',
      impact: 'Impact',
      cashAfter: 'Cash after',
    },
    pageTotalsRow: 'Totals, this page only',
    runTotalCost: (amount: string) => `All fills in this run cost ${amount} in total.`,
    previousPage: 'Previous',
    nextPage: 'Next',
    pageLabel: (shown: number, total: number) =>
      `${String(shown)} of ${String(total)} fills shown`,
    /**
     * Whether the window the run scored was real price history.
     * Ingestion writes a bar for every session in a fetched span and carries
     * the previous close into the ones the vendor never supplied, so a window
     * can look complete and still be part invention. The wording says
     * "carried", not "missing": the rows are there, and that is the problem.
     */
    barQualityTitle: 'Price history behind this run',
    barQualitySubtitle: 'How much of the window was fetched, and how much was carried forward',
    barQualitySessions: 'Sessions in window',
    barQualityStored: 'Bars stored',
    barQualityReal: 'Fetched prices',
    barQualityCarried: 'Carried prices',
    /**
     * Absent, not clean. A window with nothing stored for it cannot be
     * counted, and printing a zero would say the run ran on real prices
     * throughout - which is the one thing nobody can know here.
     */
    barQualityUnknown:
      'No bars are stored for this window now, so how much of it was real price history cannot be counted.',
    barQualityClean: 'Every session in this window has a price the vendor supplied.',
    barQualityCarriedNote: (carried: number, sessions: number) =>
      `${String(carried)} of ${String(sessions)} sessions carry the previous close rather than a price the vendor supplied. Returns on those sessions are zero by construction, so every figure above is computed partly on prices that never traded.`,
    barQualityUnwrittenNote: (unwritten: number) =>
      `${String(unwritten)} sessions in this window have no bar stored at all, so the run saw a shorter series than the window describes.`,
    configTitle: 'Run configuration',
    startingCash: 'Starting cash',
    costModel: 'Cost model',
    costModelConfig: 'Cost model settings',
    seed: 'Seed',
    job: 'Job',
    impactModel: 'Impact model',
    positionSizer: 'Position sizer',
    benchmarkPolicy: 'Benchmark policy',
    timeframe: 'Timeframe',
    resolvedParameters: 'Resolved parameters',
    sessions: (count: number) => `${String(count)} session${count === 1 ? '' : 's'}`,
    noSimulationConfig:
      'This run was recorded before the frozen simulation configuration was kept, so the round lot, impact parameters, benchmark symbol, execution delay, pinned indicator configurations and model artifact digest are not known for it. They are not shown as zeroes.',
    /**
     * The ticker named here is the one the benchmark was actually computed on,
     * read off the run's own frozen simulation configuration - never the
     * strategy's traded symbol. The two can differ: runs frozen against an
     * index were read back as benchmarked on the share they traded, which is
     * a claim the figures beside it do not support.
     */
    lead: (strategy: string, period: string, range: string, benchmarkSymbol: string) =>
      `${strategy} · ${period} ${range} · against buy and hold on ${benchmarkSymbol}`,
    /**
     * A run with no frozen record cannot say what it was benchmarked on, so
     * the sentence says that instead of naming the traded symbol, which would
     * be the same false claim with a different cause.
     */
    leadWithoutBenchmarkSymbol: (strategy: string, period: string, range: string) =>
      `${strategy} · ${period} ${range} · against buy and hold on a symbol this run did not record`,
  },
  job: {
    title: 'Job',
    cancel: 'Cancel',
    retry: 'Retry',
    cancelling: 'Cancelling…',
    retrying: 'Retrying…',
    cancelRequested: 'Cancellation requested.',
    progressLabel: 'Progress',
    progressLabelFor: (jobId: number) => `Progress of job ${String(jobId)}`,
    attemptLabel: (attempt: number) => `attempt ${String(attempt)}`,
    heartbeatLabel: 'last heartbeat',
    trialsLabel: (done: number, total: number) => `${String(done)}/${String(total)} trials`,
    fitsLabel: (done: number, total: number) => `${String(done)}/${String(total)} fits`,
    missing: 'That job is no longer on record.',
  },
  exportMenu: {
    label: 'Download',
    datasetLabel: {
      [EXPORT_DATASET.equityCurve]: 'Equity curve CSV',
      [EXPORT_DATASET.trades]: 'Trades CSV',
      [EXPORT_DATASET.metrics]: 'Metrics CSV',
    } as Record<string, string>,
  },
} as const;
