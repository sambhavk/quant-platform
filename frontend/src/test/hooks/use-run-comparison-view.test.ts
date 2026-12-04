/**
 * Which symbol Compare's benchmark curves are grouped and labelled by.
 *
 * A benchmark curve belongs to the symbol it was computed on, not to the
 * symbol the run traded. Labelling it with the traded one made an index
 * benchmark read as a single share; grouping by the traded one also drew one
 * shared index curve once per ticker, so the same grey line appeared twice.
 * A run with no frozen record must say it does not know rather than fall back
 * to its traded symbol.
 */
import { describe, expect, it } from 'vitest';
import { seriesOf } from '@/hooks/use-run-comparison-view';
import type { RunComparison, RunSummary } from '@/types/domain';

const INDEX_SYMBOL = '^NSEI';
const FIRST_TRADED_SYMBOL = 'RELIANCE';
const SECOND_TRADED_SYMBOL = 'INFY';
const BENCHMARK_VALUES = [100, 110];
const IS_BENCHMARK_SHOWN = true;

const runWith = (id: number, symbol: string, benchmarkSymbol: string | null): RunSummary => ({
  id,
  run_group_id: `group-${String(id)}`,
  strategy_version_id: id,
  period: 'test',
  start_date: '2026-01-01',
  end_date: '2026-06-30',
  starting_capital: '100000',
  metrics: {},
  benchmark_metrics: {},
  trade_count: 0,
  total_cost: '0',
  cost_model_key: 'zero',
  seed: 7,
  strategy_name: 'Momentum',
  version_number: 1,
  symbol,
  benchmark_symbol: benchmarkSymbol,
});

const comparisonOf = (runs: readonly RunSummary[]): RunComparison => ({
  runs: [...runs],
  align: 'session_ordinal',
  normalize: 'none',
  aligned_dates: [],
  aligned_ordinals: [1, 2],
  series: Object.fromEntries(runs.map((run) => [String(run.id), BENCHMARK_VALUES])),
  benchmark_series: Object.fromEntries(runs.map((run) => [String(run.id), BENCHMARK_VALUES])),
});

const benchmarkCurvesOf = (comparison: RunComparison) =>
  seriesOf(comparison, IS_BENCHMARK_SHOWN).filter((one) => one.dashed === true);

describe('seriesOf benchmark curves', () => {
  it('draws one curve for two tickers sharing an index benchmark', () => {
    const curves = benchmarkCurvesOf(
      comparisonOf([
        runWith(8, FIRST_TRADED_SYMBOL, INDEX_SYMBOL),
        runWith(9, SECOND_TRADED_SYMBOL, INDEX_SYMBOL),
      ]),
    );

    expect(curves).toHaveLength(1);
    expect(curves[0]?.label).toContain(INDEX_SYMBOL);
    expect(curves[0]?.label).not.toContain(FIRST_TRADED_SYMBOL);
    expect(curves[0]?.label).not.toContain(SECOND_TRADED_SYMBOL);
  });

  it('names the benchmark symbol, not the traded one, for a single run', () => {
    const curves = benchmarkCurvesOf(
      comparisonOf([runWith(8, FIRST_TRADED_SYMBOL, INDEX_SYMBOL)]),
    );

    expect(curves).toHaveLength(1);
    expect(curves[0]?.label).toContain(INDEX_SYMBOL);
    expect(curves[0]?.label).not.toContain(FIRST_TRADED_SYMBOL);
  });

  it('says the symbol was not recorded when the run kept no frozen config', () => {
    const curves = benchmarkCurvesOf(comparisonOf([runWith(8, FIRST_TRADED_SYMBOL, null)]));

    expect(curves).toHaveLength(1);
    expect(curves[0]?.label).toContain('did not record');
    expect(curves[0]?.label).not.toContain(FIRST_TRADED_SYMBOL);
  });
});
