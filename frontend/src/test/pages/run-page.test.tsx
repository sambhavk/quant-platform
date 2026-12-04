/**
 * B5 at the headline: the run's top readout must explain an absent metric,
 * not print a bare dash beside the grid that does explain it.
 *
 * Runs stored before `exposure`, `turnover` and `hit_rate` existed carry no
 * value for them, and a headline that showed only a dash would read as a
 * rendering fault rather than as a run that predates the metric. The service
 * module is the mock boundary, so the screen is tested without a backend.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { renderScreen } from '@/test/render-screen';
import { COPY_RUNS, METRIC_KEY } from '@/constants/copy-runs';
import { MISSING_VALUE } from '@/constants/formats';
import { readRun } from '@/services/run-service';
import { RunPage } from '@/pages/run-page';
import type { RunDetail } from '@/types/domain';

vi.mock('@/services/run-service', () => ({
  readRun: vi.fn(),
  readEquityCurve: vi.fn(),
  listRunTrades: vi.fn(),
  submitRun: vi.fn(),
  runExportUrl: vi.fn(() => ''),
}));

const mockedReadRun = vi.mocked(readRun);

const RUN_ID = 7;
const ROUTE = { path: '/runs/:runId', at: `/runs/${String(RUN_ID)}` };
const ZERO_PERCENT = '0.00%';

/** A run from before the three metrics existed: no stored value for them. */
const legacyRun = (): RunDetail => ({
  id: RUN_ID,
  run_group_id: 'group-1',
  strategy_version_id: 1,
  period: 'test',
  start_date: '2020-01-01',
  end_date: '2020-12-31',
  starting_capital: '100000',
  metrics: { [METRIC_KEY.cumulativeReturn]: 0.1 },
  benchmark_metrics: {},
  trade_count: 0,
  total_cost: '0',
  cost_model_key: 'none',
  seed: 1,
  timeframe: '1d',
  impact_model_key: 'none',
  position_sizer_key: 'fixed_capital_fraction',
  benchmark_policy_key: 'buy_and_hold',
  cost_model_config: {},
  resolved_parameters: {},
});

/**
 * The headline figures sit in a definition list, which carries no accessible
 * role of its own, so the headline cell is identified by its `dd` parent
 * rather than by a role or a class.
 */
const isHeadlineFigure = (element: HTMLElement): boolean =>
  element.parentElement?.tagName === 'DD';

describe('the run detail headline', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('explains an absent metric instead of showing a bare dash', async () => {
    mockedReadRun.mockResolvedValue(legacyRun());

    renderScreen(<RunPage />, ROUTE);

    const explained = await screen.findAllByLabelText(COPY_RUNS.detail.metricAbsentForRun);
    const headlineCells = explained.filter(isHeadlineFigure);
    expect(headlineCells.length).toBeGreaterThanOrEqual(1);
    for (const cell of headlineCells) {
      expect(cell).toHaveTextContent(MISSING_VALUE);
      expect(cell).not.toHaveTextContent(ZERO_PERCENT);
      expect(cell).toHaveAttribute('title', COPY_RUNS.detail.metricAbsentForRun);
    }
  });
});
