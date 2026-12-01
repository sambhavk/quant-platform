/**
 * How a run's metrics are named and written (S-12.6, S-12.9).
 *
 * One declaration, read by the metric grid, the Runs list and Compare: the
 * same figure must not be a percentage on one screen and a ratio on another,
 * and the order the six appear in is part of how the screen reads.
 */
import { COPY_RUNS, METRIC_KEY } from '@/constants/copy-runs';
import {
  MISSING_VALUE,
  formatMoney,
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

export const METRIC_DESCRIPTORS: readonly MetricDescriptor[] = [
  {
    key: METRIC_KEY.cumulativeReturn,
    label: COPY_RUNS.metricLabel[METRIC_KEY.cumulativeReturn] ?? METRIC_KEY.cumulativeReturn,
    format: formatSignedPercent,
  },
  {
    key: METRIC_KEY.sharpeRatio,
    label: COPY_RUNS.metricLabel[METRIC_KEY.sharpeRatio] ?? METRIC_KEY.sharpeRatio,
    format: formatRatio,
  },
  {
    key: METRIC_KEY.maximumDrawdown,
    label: COPY_RUNS.metricLabel[METRIC_KEY.maximumDrawdown] ?? METRIC_KEY.maximumDrawdown,
    format: formatSignedPercent,
  },
  {
    key: METRIC_KEY.averageDailyReturn,
    label:
      COPY_RUNS.metricLabel[METRIC_KEY.averageDailyReturn] ?? METRIC_KEY.averageDailyReturn,
    format: formatFixed(DAILY_RETURN_DIGITS),
  },
  {
    key: METRIC_KEY.stdDailyReturn,
    label: COPY_RUNS.metricLabel[METRIC_KEY.stdDailyReturn] ?? METRIC_KEY.stdDailyReturn,
    format: formatFixed(DAILY_DEVIATION_DIGITS),
  },
  {
    key: METRIC_KEY.finalValue,
    label: COPY_RUNS.metricLabel[METRIC_KEY.finalValue] ?? METRIC_KEY.finalValue,
    format: formatMoney,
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
