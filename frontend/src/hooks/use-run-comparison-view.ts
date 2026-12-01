/**
 * What Compare's table and chart are made of (S-12.8).
 *
 * The rows, the ranking and the curves are readings of a comparison, not
 * layout, so they live here: the page arranges what this returns. Ranking in
 * particular is a claim - "best in this row" - and it is only made when every
 * run in the comparison makes the same in-sample or out-of-sample claim.
 */
import { METRIC_DESCRIPTORS, formatMetric } from '@/constants/metrics';
import { NO_ITEMS } from '@/constants/config';
import { COPY_RUNS, METRIC_KEY } from '@/constants/copy-runs';
import { EXTRA_COPY } from '@/constants/copy-system';
import {
  MISSING_VALUE,
  formatCount,
  formatMoney,
  formatRange,
  formatRatio,
} from '@/constants/formats';
import { BENCHMARK_COLOUR, colourFor } from '@/constants/plot';
import { formatWireDecimal } from '@/constants/wire-decimals';
import { sampleLabelFor } from './use-run-detail';
import type { ChartSeries } from '@/types/chart';
import type { RunComparison, RunSummary } from '@/types/domain';

const ONE_CLAIM = 1;
const ONE_RUN = 1;
const ARIA_SEPARATOR = '; ';
const BENCHMARK_KEY_PREFIX = 'benchmark-';
const BENCHMARK_KEY_SEPARATOR = '-';
const SIGNATURE_SEPARATOR = '|';
const VALUE_SEPARATOR = ',';

/** A row of the metric table: either a fact about the run or a measured metric. */
export type ComparisonRow =
  | { label: string; isMetric: false; render: (run: RunSummary) => string }
  | {
      label: string;
      isMetric: true;
      metricKey: string;
      isHigherBetter: boolean;
      render: (value: number | undefined) => string;
    };

const ROW_COPY = EXTRA_COPY.compare.rows;

/**
 * Which way is better, by metric: a drawdown is a negative fraction, so the
 * best drawdown is the largest value and not the smallest, and a dispersion is
 * the one figure where less is better.
 */
const IS_HIGHER_BETTER: Record<string, boolean> = {
  [METRIC_KEY.cumulativeReturn]: true,
  [METRIC_KEY.sharpeRatio]: true,
  [METRIC_KEY.averageDailyReturn]: true,
  [METRIC_KEY.stdDailyReturn]: false,
  [METRIC_KEY.maximumDrawdown]: true,
  [METRIC_KEY.finalValue]: true,
};

/**
 * The metric rows are the shared descriptors in their shared order, written by
 * the shared formatter: a figure must not read one way here and another way on
 * the run it came from.
 */
const METRIC_ROWS: readonly ComparisonRow[] = METRIC_DESCRIPTORS.map((descriptor) => ({
  label: descriptor.label,
  isMetric: true,
  metricKey: descriptor.key,
  isHigherBetter: IS_HIGHER_BETTER[descriptor.key] ?? true,
  render: (value: number | undefined) => formatMetric(descriptor.key, value),
}));

export const COMPARISON_ROWS: readonly ComparisonRow[] = [
  {
    label: ROW_COPY.kind,
    isMetric: false,
    render: (run) => run.strategy_kind ?? MISSING_VALUE,
  },
  {
    label: ROW_COPY.period,
    isMetric: false,
    render: (run) => COPY_RUNS.periodLabel[run.period] ?? run.period,
  },
  {
    label: ROW_COPY.sample,
    isMetric: false,
    render: (run) => sampleLabelFor(run.period, run.strategy_kind) ?? MISSING_VALUE,
  },
  { label: ROW_COPY.ticker, isMetric: false, render: (run) => run.symbol ?? MISSING_VALUE },
  {
    label: ROW_COPY.span,
    isMetric: false,
    render: (run) => formatRange(run.start_date, run.end_date),
  },
  ...METRIC_ROWS,
  { label: ROW_COPY.trades, isMetric: false, render: (run) => formatCount(run.trade_count) },
  {
    label: ROW_COPY.costs,
    isMetric: false,
    render: (run) => formatWireDecimal(run.total_cost),
  },
];

/**
 * Whether one ranking across these runs means anything: a validation figure
 * and a test figure are different claims, so a row is only marked when every
 * run makes the same one.
 */
export const isSampleClaimShared = (runs: readonly RunSummary[]): boolean =>
  new Set(runs.map((run) => sampleLabelFor(run.period, run.strategy_kind))).size <= ONE_CLAIM;

/** A run as a column header and a legend entry: `#12 Momentum v3`. */
export const runLabel = (run: RunSummary): string =>
  `#${String(run.id)} ${COPY_RUNS.versionedName(run.strategy_name, run.version_number)}`;

export const metricOf = (run: RunSummary, metricKey: string): number | undefined => {
  const value = run.metrics[metricKey];
  return value === undefined || !Number.isFinite(value) ? undefined : value;
};

/** The emphasised value of a row, or undefined when no run reported it. */
export const bestMetricOf = (
  runs: readonly RunSummary[],
  metricKey: string,
  isHigherBetter: boolean,
): number | undefined => {
  const values = runs
    .map((run) => metricOf(run, metricKey))
    .filter((value): value is number => value !== undefined);
  if (values.length === NO_ITEMS) return undefined;
  return isHigherBetter ? Math.max(...values) : Math.min(...values);
};

/**
 * Exactly one of the two axes comes back populated, so the axis is whichever
 * one has values rather than whichever one the control asked for.
 */
export const axisOf = (comparison: RunComparison): readonly string[] =>
  comparison.aligned_dates.length > NO_ITEMS
    ? comparison.aligned_dates
    : comparison.aligned_ordinals.map((ordinal) => String(ordinal));

/**
 * Two runs of one strategy over one period buy and hold the same shares on
 * the same sessions, so their benchmarks are the same curve drawn twice: at
 * four runs that is four identical grey lines over the ones being read. The
 * curves are collapsed when they are equal rather than when they look
 * related, so a run on another ticker or another span keeps its own.
 */
interface BenchmarkGroup {
  runIds: number[];
  symbol: string;
  values: readonly (number | null)[];
}

const benchmarkGroupsOf = (comparison: RunComparison): readonly BenchmarkGroup[] => {
  const groups = new Map<string, BenchmarkGroup>();
  Object.entries(comparison.benchmark_series).forEach(([runId, values]) => {
    const run = comparison.runs.find((one) => String(one.id) === runId);
    const symbol = run?.symbol ?? MISSING_VALUE;
    const signature = `${symbol}${SIGNATURE_SEPARATOR}${values.join(VALUE_SEPARATOR)}`;
    const group = groups.get(signature);
    if (group === undefined) {
      groups.set(signature, { runIds: [Number(runId)], symbol, values });
      return;
    }
    group.runIds.push(Number(runId));
  });
  return [...groups.values()];
};

const benchmarkLabelOf = (group: BenchmarkGroup): string =>
  group.runIds.length === ONE_RUN
    ? EXTRA_COPY.compare.benchmarkLabel(group.runIds[0] ?? Number.NaN, group.symbol)
    : EXTRA_COPY.compare.benchmarkSharedLabel(group.symbol);

export const seriesOf = (
  comparison: RunComparison,
  isBenchmarkShown: boolean,
): readonly ChartSeries[] => {
  const runCurves: ChartSeries[] = comparison.runs.map((run, index) => ({
    key: String(run.id),
    label: runLabel(run),
    colour: colourFor(index),
    axis: 'left',
    values: comparison.series[String(run.id)] ?? [],
  }));
  if (!isBenchmarkShown) return runCurves;
  const benchmarkCurves: ChartSeries[] = benchmarkGroupsOf(comparison).map((group) => ({
    key: `${BENCHMARK_KEY_PREFIX}${group.runIds.join(BENCHMARK_KEY_SEPARATOR)}`,
    label: benchmarkLabelOf(group),
    colour: BENCHMARK_COLOUR,
    axis: 'left' as const,
    values: group.values,
    dashed: true,
  }));
  return [...runCurves, ...benchmarkCurves];
};

/**
 * Where each curve ends, in the unit the chart is drawn in: an indexed curve
 * ends at a number of index points, an as-traded one at an amount of cash.
 * Reading cash with the ratio format would print two decimals of a rupee
 * figure and call it a ratio.
 */
const lastReported = (values: readonly (number | null)[], isIndexed: boolean): string => {
  for (let index = values.length - 1; index >= 0; index -= 1) {
    const value = values[index];
    if (value !== null && value !== undefined) {
      return isIndexed ? formatRatio(value) : formatMoney(value);
    }
  }
  return MISSING_VALUE;
};

export const chartAriaLabel = (series: readonly ChartSeries[], isIndexed: boolean): string =>
  `${EXTRA_COPY.compare.chartAriaIntro} ${series
    .map((one) =>
      EXTRA_COPY.compare.seriesEndsAt(one.label, lastReported(one.values, isIndexed)),
    )
    .join(ARIA_SEPARATOR)}.`;
