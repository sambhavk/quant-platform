/**
 * What a run's screen is made of, decided outside the screen.
 *
 * The page lays these out; it does not work them out. Which figures carry a
 * sign, which rows the Configuration tab has and in what order, what the
 * equity chart's three curves are, and what a page of fills adds up to are all
 * readings of a run, so they live here where they can be read once and tested
 * without a render.
 */
import { COPY } from '@/constants/copy';
import { COPY_RUNS, COST_COMPONENT_IMPACT, METRIC_KEY } from '@/constants/copy-runs';
import { MISSING_VALUE, formatCount, formatRange } from '@/constants/formats';
import { NO_ITEMS } from '@/constants/config';
import { PRICE_COLOUR, colourFor } from '@/constants/plot';
import { formatWireDecimal, parseWireNumber, sumWireNumbers } from '@/constants/wire-decimals';
import type { ChartSeries } from '@/types/chart';
import type {
  BarQuality,
  EquityCurve,
  FrozenSimulationConfig,
  RunDetail,
  TradeRow,
} from '@/types/domain';

const ZERO_LEVEL = 0;
const PORTFOLIO_SERIES_KEY = 'portfolio_value';
const BENCHMARK_SERIES_KEY = 'benchmark_value';
const DRAWDOWN_SERIES_KEY = 'drawdown';
const PORTFOLIO_COLOUR_INDEX = 0;
const DRAWDOWN_COLOUR_INDEX = 3;
const RECORD_SEPARATOR = ' · ';
const RECORD_PAIR = '=';
const ID_SEPARATOR = ', ';

/**
 * The metrics that are a gain or a loss, and so carry a `+` or `−` as well as
 * a colour: a Sharpe of -0.2 is a poor score, not a loss, and painting it red
 * would say something the figure does not.
 */
const SIGNED_METRIC_KEYS: readonly string[] = [
  METRIC_KEY.cumulativeReturn,
  METRIC_KEY.maximumDrawdown,
];

export const signClassOf = (
  metricKey: string,
  value: number | undefined,
): string | undefined => {
  if (value === undefined || !SIGNED_METRIC_KEYS.includes(metricKey)) return undefined;
  if (value > ZERO_LEVEL) return 'up';
  return value < ZERO_LEVEL ? 'down' : undefined;
};

/** An open wire object as one line, with no key invented and none dropped. */
export const describeRecord = (record: Record<string, unknown>): string => {
  const parts = Object.entries(record).map(
    ([key, value]) => `${key}${RECORD_PAIR}${String(value)}`,
  );
  return parts.length === NO_ITEMS ? MISSING_VALUE : parts.join(RECORD_SEPARATOR);
};

export const impactOf = (trade: TradeRow): number | null =>
  parseWireNumber(trade.cost_breakdown[COST_COMPONENT_IMPACT]);

/**
 * The strategy, its version, the window and the benchmark, as the lead
 * sentence.
 *
 * The ticker in it is the run's frozen `benchmark_symbol`, the symbol the
 * benchmark figures beside it were actually computed on, not the strategy's
 * traded symbol: a run frozen against an index must read back as benchmarked
 * against that index however it was traded. With no frozen record there is no
 * honest symbol to print, so none is printed.
 */
export const leadOf = (run: RunDetail): string => {
  const strategy = COPY_RUNS.versionedName(run.strategy_name, run.version_number);
  const period = COPY_RUNS.periodLabel[run.period] ?? run.period;
  const range = formatRange(run.start_date, run.end_date);
  const benchmarkSymbol = run.simulation_config?.benchmark_symbol;
  if (benchmarkSymbol === undefined) {
    return COPY_RUNS.detail.leadWithoutBenchmarkSymbol(strategy, period, range);
  }
  return COPY_RUNS.detail.lead(strategy, period, range, benchmarkSymbol);
};

export const equitySeriesOf = (curve: EquityCurve): readonly ChartSeries[] => [
  {
    key: PORTFOLIO_SERIES_KEY,
    label: COPY_RUNS.detail.portfolioSeries,
    colour: colourFor(PORTFOLIO_COLOUR_INDEX),
    axis: 'left',
    values: curve.portfolio_value,
  },
  {
    key: BENCHMARK_SERIES_KEY,
    label: COPY_RUNS.detail.benchmarkSeries,
    colour: PRICE_COLOUR,
    axis: 'left',
    values: curve.benchmark_value,
    dashed: true,
  },
  {
    key: DRAWDOWN_SERIES_KEY,
    label: COPY_RUNS.detail.drawdownSeries,
    colour: colourFor(DRAWDOWN_COLOUR_INDEX),
    axis: 'right',
    values: curve.drawdown,
  },
];

export interface ConfigurationRow {
  label: string;
  value: string;
}

/**
 * What the run was submitted with. The rows the frozen record adds are only
 * added when there is one: a run written before that column existed must say
 * so rather than print a zero round lot nobody recorded.
 */
export const configurationRows = (
  run: RunDetail,
  frozen: FrozenSimulationConfig | null,
): readonly ConfigurationRow[] => {
  const always: ConfigurationRow[] = [
    { label: COPY_RUNS.detail.startingCash, value: formatWireDecimal(run.starting_capital) },
    { label: COPY_RUNS.detail.costModel, value: run.cost_model_key },
    { label: COPY_RUNS.detail.impactModel, value: run.impact_model_key },
    { label: COPY_RUNS.detail.positionSizer, value: run.position_sizer_key },
    { label: COPY_RUNS.detail.benchmarkPolicy, value: run.benchmark_policy_key },
    { label: COPY_RUNS.detail.timeframe, value: run.timeframe },
    { label: COPY_RUNS.detail.job, value: String(run.job_id ?? MISSING_VALUE) },
    {
      label: COPY_RUNS.detail.resolvedParameters,
      value: describeRecord(run.resolved_parameters),
    },
    { label: COPY_RUNS.detail.costModelConfig, value: describeRecord(run.cost_model_config) },
    { label: COPY_RUNS.detail.seed, value: String(run.seed) },
  ];
  if (frozen === null) return always;
  return [
    ...always,
    { label: COPY.run.impactParameters, value: describeRecord(frozen.impact_model_parameters) },
    { label: COPY.run.roundLot, value: formatCount(frozen.round_lot) },
    { label: COPY.run.benchmarkSymbol, value: frozen.benchmark_symbol },
    {
      label: COPY.run.executionDelay,
      value: COPY_RUNS.detail.sessions(frozen.execution_delay_sessions),
    },
    {
      label: COPY.run.indicatorVersions,
      value: frozen.indicator_config_ids.map(String).join(ID_SEPARATOR) || MISSING_VALUE,
    },
    {
      label: COPY.run.artifactDigest,
      value: frozen.trained_model_sha256 ?? COPY.run.noArtifact,
    },
  ];
};

export interface TradePageTotals {
  cost: string;
  impact: string;
}

/** What one page of fills adds up to - and a dash where a row could not be read. */
/**
 * What a window's bar counts amount to, as a sentence rather than as numbers
 * the page has to compare itself.
 *
 * Two separate faults, and a window can have both: sessions whose bar is
 * carried from an earlier close, and sessions with no bar at all. They are
 * reported separately because the remedies differ - a carried price is a gap
 * the vendor never filled, a missing row is history that was never fetched.
 */
export interface BarQualityVerdict {
  carriedCount: number;
  unwrittenCount: number;
  isClean: boolean;
}

export const barQualityVerdictOf = (quality: BarQuality): BarQualityVerdict => {
  const unwrittenCount = Math.max(quality.session_count - quality.bar_count, NO_ITEMS);
  return {
    carriedCount: quality.filled_bar_count,
    unwrittenCount,
    isClean: quality.filled_bar_count === NO_ITEMS && unwrittenCount === NO_ITEMS,
  };
};

export const tradePageTotals = (trades: readonly TradeRow[]): TradePageTotals => ({
  cost: formatWireDecimal(
    sumWireNumbers(trades.map((trade) => parseWireNumber(trade.cost_total))),
  ),
  impact: formatWireDecimal(sumWireNumbers(trades.map(impactOf))),
});
