/**
 * What the run screen's lead sentence claims the run was measured against.
 *
 * The sentence is the only place a person is told which symbol the benchmark
 * figures belong to, so it must name the run's own frozen `benchmark_symbol`
 * and nothing else. Runs frozen against an index while trading a single share
 * were read back as benchmarked on that share, which made the benchmark
 * column look like a comparison it was not; and a run with no frozen record
 * must say it does not know rather than substitute the traded symbol.
 */
import { describe, expect, it } from 'vitest';
import { leadOf } from '@/hooks/use-run-detail-view';
import type { FrozenSimulationConfig, RunDetail } from '@/types/domain';

const TRADED_SYMBOL = 'RELIANCE';
const INDEX_SYMBOL = '^NSEI';

const frozenConfig: FrozenSimulationConfig = {
  round_lot: 1,
  execution_delay_sessions: 1,
  impact_model_key: 'none',
  impact_model_parameters: {},
  benchmark_symbol: INDEX_SYMBOL,
  indicator_config_ids: [],
  trained_model_sha256: null,
};

const runWith = (simulationConfig: FrozenSimulationConfig | null): RunDetail => ({
  id: 11,
  run_group_id: 'group-11',
  strategy_version_id: 4,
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
  version_number: 2,
  symbol: TRADED_SYMBOL,
  timeframe: 'daily',
  impact_model_key: 'none',
  position_sizer_key: 'fixed_capital_fraction',
  benchmark_policy_key: 'buy_and_hold',
  cost_model_config: {},
  simulation_config: simulationConfig,
  resolved_parameters: {},
});

describe('leadOf', () => {
  it('names the frozen benchmark symbol, not the traded symbol', () => {
    const lead = leadOf(runWith(frozenConfig));

    expect(lead).toContain(`buy and hold on ${INDEX_SYMBOL}`);
    expect(lead).not.toContain(TRADED_SYMBOL);
  });

  it('names the benchmark symbol when it is the traded symbol too', () => {
    const lead = leadOf(runWith({ ...frozenConfig, benchmark_symbol: TRADED_SYMBOL }));

    expect(lead).toContain(`buy and hold on ${TRADED_SYMBOL}`);
  });

  it('says the symbol was not recorded when the run kept no frozen config', () => {
    const lead = leadOf(runWith(null));

    expect(lead).toContain('did not record');
    expect(lead).not.toContain(TRADED_SYMBOL);
    expect(lead).not.toContain(INDEX_SYMBOL);
  });

  it('still carries the strategy, its version and the window', () => {
    const lead = leadOf(runWith(frozenConfig));

    expect(lead).toContain('Momentum');
    expect(lead).toContain('v2');
    expect(lead).toContain('Test period');
  });
});
