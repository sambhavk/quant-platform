/**
 * The copy the Compare and System screens need and `copy.ts` does not carry.
 *
 * A second module rather than an edit to `copy.ts`, which is shared: one
 * object with the same `<screen>.<key>` shape, so a string still has exactly
 * one home and a screen imports both without thinking about it.
 */
import { COPY } from './copy';

/**
 * How a benchmark curve names itself when the run kept no frozen simulation
 * config: the same register the run screen's lead sentence uses, because both
 * are refusing to guess rather than reporting a value.
 */
const UNRECORDED_SYMBOL = 'a symbol this run did not record';

export const EXTRA_COPY = {
  compare: {
    addRun: 'Add a run',
    chartTitleIndexed: 'Portfolio value, indexed to 100',
    chartTitleAsTraded: 'Portfolio value, as traded',
    chartSubtitleOrdinal: 'Session 1 of each run aligned at the left edge',
    chartSubtitleDate: 'Aligned on the calendar date',
    valueAxis: 'Portfolio value',
    benchmarkLabelControl: 'Buy and hold',
    benchmarkShown: 'Drawn',
    benchmarkHidden: 'Hidden',
    chartAriaIntro:
      'One curve per run, and one benchmark curve per distinct benchmark symbol and span.',
    seriesEndsAt: (label: string, lastValue: string): string => `${label} ends at ${lastValue}`,
    tableTitle: 'Metric by run',
    tableSubtitle: 'The best value in each row is emphasised',
    tableSubtitleMixedSample:
      'No value is emphasised: these runs do not make the same in-sample or out-of-sample claim, so their figures are not one ranking.',
    metricColumn: 'Metric',
    bestInRow: 'best in row',
    /**
     * Two runs benchmarked on one symbol can still have two benchmark curves,
     * so the run id is part of the label: without it both legend entries read
     * the same. The symbol is the one the benchmark was computed on, never the
     * traded one - a run can trade a share and be measured against an index.
     */
    benchmarkLabel: (runId: number, symbol: string): string =>
      `${COPY.run.benchmarkColumn} · #${String(runId)} ${symbol}`,
    /** The same curve for every run in the comparison, so no run names it. */
    benchmarkSharedLabel: (symbol: string): string => `${COPY.run.benchmarkColumn} · ${symbol}`,
    /**
     * A run with no frozen record cannot say what it was benchmarked on, so
     * the legend says that instead of naming the traded symbol, which would be
     * the same false claim with a different cause.
     */
    benchmarkLabelUnknownSymbol: (runId: number): string =>
      `${COPY.run.benchmarkColumn} · #${String(runId)} ${UNRECORDED_SYMBOL}`,
    /** The shared curve of runs that all kept no frozen record. */
    benchmarkSharedLabelUnknownSymbol: `${COPY.run.benchmarkColumn} · ${UNRECORDED_SYMBOL}`,
    caption:
      'A run benchmarked on another symbol or measured over another span is comparable on its risk-adjusted figures, not on its cumulative return. A shorter run simply ends earlier; the curve is not continued past its last session.',
    /**
     * The metric rows are not named here: they are the shared metric
     * descriptors' own labels, so Compare and the run detail write the same
     * metric under the same name and in the same format.
     */
    rows: {
      kind: 'Kind',
      period: 'Range',
      sample: 'Sample',
      ticker: 'Ticker',
      span: 'Span held',
      trades: 'Trades',
      costs: 'Costs paid',
    },
  },
  system: {
    confirmDelete: 'Delete it',
    lead: 'The two things that are true across every strategy: what the worker is doing, and what is on disk. Everything else about a model or a run belongs to the version that produced it.',
    tabsLabel: 'System sections',
    runningLabel: 'running',
    problemLabel: 'problem',
    problemsLabel: 'problems',
    jobsNote:
      'One worker, polling Postgres. A job that stops sending a heartbeat is released back to the queue and retried up to three times. This is where a long search is cancelled and a failed run says why.',
    jobsCaption:
      'A window the vendor has no bars for is a succeeded job that wrote nothing, not a failure.',
    anyOption: 'Any',
    statusFilterLabel: 'Status',
    typeFilterLabel: 'Type',
    jobColumns: { type: 'Type', attempt: 'Attempt' },
    actionsColumn: '',
    spanColumn: 'Span held',
    jobStatuses: {
      queued: 'Queued',
      running: 'Running',
      succeeded: 'Succeeded',
      failed: 'Failed',
      cancelled: 'Cancelled',
    },
    jobTypes: {
      backtest: 'Backtest',
      hyperparameter_search: 'Hyperparameter search',
      model_fit: 'Model fit',
      bar_fetch: 'Bar fetch',
    },
    heartbeatNow: 'now',
    heartbeatAgo: 'ago',
    storageNote:
      'Disk, not research. Which model a version uses is on that version’s Backtest tab; this tab only answers whether the file it names is still there and what the store is costing you.',
    artifactsCaption:
      'Superseded files are kept so an old run still points at the artifact it used. The check reports a finding and never deletes a file on its own.',
    artifactsEmpty: 'No model artifact has been written yet.',
    notReconciled:
      'The store and the database disagree. Delete an orphan file, or refit the version whose file is missing.',
    barsCaption:
      'Only a ticker no strategy names can have its bars deleted, and they come back the next time something asks for that span.',
    barsEmpty: 'No bars are stored yet.',
    barsEstimate: 'estimated',
    fileCountLabel: 'files',
    tickerCountLabel: 'tickers',
    registryNote:
      'Reported, never raised: a stored key no registry resolves is something to see and decide about, because the implementation it names may simply have been renamed.',
  },
} as const;
