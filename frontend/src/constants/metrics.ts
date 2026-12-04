/**
 * How a run's metrics are named and written.
 *
 * One declaration, read by the metric grid, the Runs list and Compare: the
 * same figure must not be a percentage on one screen and a ratio on another,
 * and the order they appear in is part of how the screen reads.
 */
import { COPY_RUNS, METRIC_KEY } from '@/constants/copy-runs';
import {
  MISSING_VALUE,
  formatMoney,
  formatMultiple,
  formatPercent,
  formatRatio,
  formatSignedPercent,
} from '@/constants/formats';

const DAILY_RETURN_DIGITS = 5;
const DAILY_DEVIATION_DIGITS = 4;

export interface MetricDescriptor {
  key: string;
  label: string;
  format: (value: number) => string;
}

const formatFixed = (digits: number) => (value: number) => value.toFixed(digits);

/**
 * How a metric key is named to a person. A key the catalog has no wording for
 * is written as it came rather than hidden, so a metric added on the server
 * still reads as itself here.
 */
export const metricLabelOf = (key: string): string => COPY_RUNS.metricLabel[key] ?? key;

export const METRIC_DESCRIPTORS: readonly MetricDescriptor[] = [
  {
    key: METRIC_KEY.cumulativeReturn,
    label: metricLabelOf(METRIC_KEY.cumulativeReturn),
    format: formatSignedPercent,
  },
  {
    key: METRIC_KEY.sharpeRatio,
    label: metricLabelOf(METRIC_KEY.sharpeRatio),
    format: formatRatio,
  },
  {
    key: METRIC_KEY.maximumDrawdown,
    label: metricLabelOf(METRIC_KEY.maximumDrawdown),
    format: formatSignedPercent,
  },
  {
    key: METRIC_KEY.averageDailyReturn,
    label: metricLabelOf(METRIC_KEY.averageDailyReturn),
    format: formatFixed(DAILY_RETURN_DIGITS),
  },
  {
    key: METRIC_KEY.stdDailyReturn,
    label: metricLabelOf(METRIC_KEY.stdDailyReturn),
    format: formatFixed(DAILY_DEVIATION_DIGITS),
  },
  {
    key: METRIC_KEY.finalValue,
    label: metricLabelOf(METRIC_KEY.finalValue),
    format: formatMoney,
  },
  {
    key: METRIC_KEY.exposure,
    label: metricLabelOf(METRIC_KEY.exposure),
    format: formatPercent,
  },
  {
    key: METRIC_KEY.turnover,
    label: metricLabelOf(METRIC_KEY.turnover),
    format: formatMultiple,
  },
  {
    key: METRIC_KEY.hitRate,
    label: metricLabelOf(METRIC_KEY.hitRate),
    format: formatPercent,
  },
];

/**
 * The one way a metric is written, wherever it is written. A null is a metric
 * the run does not carry, which is a dash and not a crash: `toFixed` on a
 * missing Sharpe would throw inside the render.
 */
export const formatMetric = (key: string, value: number | null | undefined): string => {
  if (value === undefined || value === null) return MISSING_VALUE;
  const descriptor = METRIC_DESCRIPTORS.find((one) => one.key === key);
  return descriptor === undefined ? formatRatio(value) : descriptor.format(value);
};

/** Which figure a cell holds: the run's own, or the benchmark's. */
export const METRIC_SERIES = {
  strategy: 'strategy',
  benchmark: 'benchmark',
} as const;

export type MetricSeries = (typeof METRIC_SERIES)[keyof typeof METRIC_SERIES];

/**
 * The metrics a benchmark never carries. Buy and hold is held from the first
 * session to the last and places no trade of its own, so its time in market,
 * turnover and hit rate are not missing data but quantities that do not
 * exist; the server omits them deliberately and the grid must say which kind
 * of absence it is showing.
 */
const BENCHMARK_EXEMPT_KEYS: readonly string[] = [
  METRIC_KEY.exposure,
  METRIC_KEY.turnover,
  METRIC_KEY.hitRate,
];

export interface MetricCell {
  text: string;
  /** Why there is no figure, or null when there is one. */
  absenceNote: string | null;
}

/**
 * One metric as a cell reads it. An absent metric is a dash and a reason,
 * never a zero: a run stored before the metric existed did not spend 0% of
 * its sessions in the market, and printing `0%` would be a false claim rather
 * than a missing one.
 */
export const metricCellOf = (
  key: string,
  value: number | null | undefined,
  series: MetricSeries,
): MetricCell => {
  if (value !== null && value !== undefined) {
    return { text: formatMetric(key, value), absenceNote: null };
  }
  const isAbsentByDesign =
    series === METRIC_SERIES.benchmark && BENCHMARK_EXEMPT_KEYS.includes(key);
  return {
    text: MISSING_VALUE,
    absenceNote: isAbsentByDesign
      ? COPY_RUNS.detail.metricAbsentForBenchmark
      : COPY_RUNS.detail.metricAbsentForRun,
  };
};
