/**
 * The manual builder's promises (S-12.4, R-9, R-18):
 * a saved version is what runs, saving adds a version rather than changing
 * one, a draft never pins an indicator configuration, and the submitted run
 * carries a date range rather than a period.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderScreen } from '@/test/render-screen';
import { COPY } from '@/constants/copy';
import { COPY_BUILDER, DEFAULT_CAPITAL_FRACTION } from '@/constants/copy-builder';
import { ROUTES } from '@/constants/routes';
import { PARAMETER_KIND_FLOAT } from '@/constants/config';
import { ApiError } from '@/services/api-error';
import { ManualBuilderPage } from '@/pages/manual-builder-page';
import { addStrategyVersion, readStrategy } from '@/services/strategy-service';
import { listCatalog } from '@/services/catalog-service';
import { listIndicators } from '@/services/indicator-service';
import { planBarFetch } from '@/services/market-data-service';
import { listRuns, submitRun } from '@/services/run-service';
import { listSymbols } from '@/services/symbol-service';
import type {
  BarFetchPlan,
  CatalogEntry,
  IndicatorRegistryEntry,
  Page,
  StrategyDetail,
  StrategyVersion,
} from '@/types/domain';

vi.mock('@/services/strategy-service', () => ({
  readStrategy: vi.fn(),
  addStrategyVersion: vi.fn(),
  createStrategy: vi.fn(),
  archiveStrategy: vi.fn(),
  listStrategies: vi.fn(),
}));
vi.mock('@/services/run-service', () => ({ listRuns: vi.fn(), submitRun: vi.fn() }));
vi.mock('@/services/indicator-service', () => ({ listIndicators: vi.fn() }));
vi.mock('@/services/catalog-service', () => ({ listCatalog: vi.fn() }));
vi.mock('@/services/market-data-service', () => ({
  DAILY_TIMEFRAME: '1d',
  planBarFetch: vi.fn(),
}));
vi.mock('@/services/symbol-service', () => ({ listSymbols: vi.fn() }));

const STRATEGY_ID = 7;
const SAVED_VERSION_ID = 31;
const SAVED_VERSION_NUMBER = 3;
const DRAFT_VERSION_NUMBER = 4;
const SEED = 1337;
const PINNED_CONFIG_ID = 12;
const ACTIVE_CONFIG_ID = 12;
const JOB_ID = 91;
const INDICATOR_KEY = 'bollinger_percent_b';
const COLUMN = 'bollinger_percent_b';
const OPERATOR = 'less_than';
const COST_MODEL = 'india_equity_delivery';
const SIZER = 'fixed_capital_fraction';
const BENCHMARK = 'buy_and_hold';
const FROM = '2024-01-01';
const TO = '2024-06-28';
const PAGE_SIZE = 50;

const pageOf = <TItem,>(items: TItem[]): Page<TItem> => ({
  items,
  total: items.length,
  limit: PAGE_SIZE,
  offset: 0,
});

const indicatorEntry = (): IndicatorRegistryEntry => ({
  indicator_key: INDICATOR_KEY,
  label: 'Bollinger %B',
  description: 'Position inside the bands.',
  input_columns: ['close'],
  output_name: COLUMN,
  version_count: 2,
  pinned_by_count: 1,
  active_config: {
    id: ACTIVE_CONFIG_ID,
    indicator_key: INDICATOR_KEY,
    version_number: 2,
    parameters: { window: 14 },
    plot_axis: 'oscillator',
    warmup_bars: 14,
    is_active: true,
    state: 'active',
    pinned_by_count: 1,
  },
});

const catalogEntry = (
  key: string,
  label: string,
  parameters: CatalogEntry['parameters'] = [],
) => ({
  key,
  label,
  parameters,
  extra: {},
});

const savedVersion = (): StrategyVersion => ({
  id: SAVED_VERSION_ID,
  strategy_id: STRATEGY_ID,
  version_number: SAVED_VERSION_NUMBER,
  config: {
    indicators: [
      {
        indicator_key: INDICATOR_KEY,
        column_name: COLUMN,
        indicator_config_id: PINNED_CONFIG_ID,
      },
    ],
    long_entry: {
      node_type: 'boolean',
      operator: 'and',
      children: [
        { node_type: 'condition', column: COLUMN, operator: OPERATOR, threshold: 0.05 },
      ],
    },
    exit_rule: null,
    short_entry: null,
    allow_short: false,
  },
  resolved_parameters: {},
  seed: SEED,
  allow_short: false,
  config_schema_version: 1,
  created_at: '2026-11-26T09:12:00Z',
});

const detail = (): StrategyDetail => ({
  id: STRATEGY_ID,
  name: 'Bollinger reversion, TCS',
  kind: 'manual',
  symbol_id: 2,
  symbol: 'TCS',
  current_version_id: SAVED_VERSION_ID,
  current_version: savedVersion(),
  versions: [savedVersion()],
});

const plan = (): BarFetchPlan => ({
  symbol: 'TCS',
  timeframe: '1d',
  requested_start: FROM,
  requested_end: TO,
  warmup_bars: 14,
  fetch_start: '2023-12-01',
  session_count: 120,
  held_count: 120,
  missing_count: 0,
  is_fetch_required: false,
});

const at = { path: ROUTES.buildManual, at: `/strategies/${String(STRATEGY_ID)}/manual` };

describe('the manual builder', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(readStrategy).mockResolvedValue(detail());
    vi.mocked(listIndicators).mockResolvedValue(pageOf([indicatorEntry()]));
    vi.mocked(planBarFetch).mockResolvedValue(plan());
    // The builder's own screen reads these two lists; the cases below assert
    // the save and submit bodies, so an empty page is enough and keeps the
    // reads from erroring on an undefined answer.
    vi.mocked(listSymbols).mockResolvedValue(pageOf([]));
    vi.mocked(listRuns).mockResolvedValue(pageOf([]));
    vi.mocked(listCatalog).mockImplementation((registry) => {
      if (registry === 'rule-operators') {
        return Promise.resolve(pageOf([catalogEntry(OPERATOR, 'is below')]));
      }
      if (registry === 'cost-models') {
        return Promise.resolve(pageOf([catalogEntry(COST_MODEL, 'India equity delivery')]));
      }
      if (registry === 'position-sizers') {
        return Promise.resolve(
          pageOf([
            catalogEntry(SIZER, 'Fixed fraction of capital', [
              {
                name: 'capital_fraction',
                label: 'Fraction',
                kind: PARAMETER_KIND_FLOAT,
                default: 1,
                minimum: 0.01,
                maximum: 1,
              },
            ]),
          ]),
        );
      }
      if (registry === 'benchmark-policies') {
        return Promise.resolve(pageOf([catalogEntry(BENCHMARK, 'Buy and hold')]));
      }
      return Promise.resolve(pageOf([]));
    });
  });

  it('shows the loading state while the strategy is being read', () => {
    vi.mocked(readStrategy).mockReturnValue(new Promise<StrategyDetail>(() => undefined));
    renderScreen(<ManualBuilderPage />, at);
    expect(screen.getByLabelText(COPY.states.loadingLabel)).toBeInTheDocument();
  });

  it('shows the error_code when the strategy cannot be read', async () => {
    vi.mocked(readStrategy).mockRejectedValue(
      new ApiError(404, { error_code: 'ERR_STRATEGY_NOT_FOUND', message: 'No such strategy.' }),
    );
    renderScreen(<ManualBuilderPage />, at);
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('ERR_STRATEGY_NOT_FOUND');
    });
  });

  it('saves the draft as the next version and never pins a configuration', async () => {
    vi.mocked(addStrategyVersion).mockResolvedValue(savedVersion());
    renderScreen(<ManualBuilderPage />, at);
    await userEvent.click(
      await screen.findByRole('button', { name: COPY_BUILDER.saveAs(DRAFT_VERSION_NUMBER) }),
    );
    await waitFor(() => {
      expect(addStrategyVersion).toHaveBeenCalledWith({
        strategyId: STRATEGY_ID,
        seed: SEED,
        allowShort: false,
        config: {
          indicators: [{ indicator_key: INDICATOR_KEY, column_name: COLUMN }],
          long_entry: {
            node_type: 'boolean',
            operator: 'and',
            children: [
              { node_type: 'condition', column: COLUMN, operator: OPERATOR, threshold: 0.05 },
            ],
          },
          short_entry: null,
          exit_rule: null,
          allow_short: false,
        },
      });
    });
  });

  it('refuses to save a rule set the server would refuse', async () => {
    renderScreen(<ManualBuilderPage />, at);
    const remove = await screen.findByRole('button', { name: 'Remove rule' });
    await userEvent.click(remove);
    expect(screen.getByText(COPY_BUILDER.rules.problemEmptyGroup)).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: COPY_BUILDER.saveAs(DRAFT_VERSION_NUMBER) }),
    ).toBeDisabled();
  });

  it('submits a saved version over a date range, never a period', async () => {
    vi.mocked(submitRun).mockResolvedValue({
      job_id: JOB_ID,
      job_type: 'backtest',
      status: 'queued',
    });
    renderScreen(<ManualBuilderPage />, at);
    await userEvent.click(
      await screen.findByRole('tab', { name: new RegExp(`^${COPY_BUILDER.tabBacktest}`) }),
    );
    await userEvent.selectOptions(
      await screen.findByLabelText(COPY_BUILDER.run.versionLabel),
      String(SAVED_VERSION_ID),
    );
    await userEvent.type(screen.getByLabelText(COPY_BUILDER.run.fromLabel), FROM);
    await userEvent.type(screen.getByLabelText(COPY_BUILDER.run.toLabel), TO);

    const run = screen.getByRole('button', { name: COPY_BUILDER.run.submit });
    await waitFor(() => {
      expect(run).toBeEnabled();
    });
    await userEvent.click(run);

    await waitFor(() => {
      expect(submitRun).toHaveBeenCalledWith(
        expect.objectContaining({
          strategy_version_id: SAVED_VERSION_ID,
          start_date: FROM,
          end_date: TO,
          cost_model_key: COST_MODEL,
          position_sizer_key: SIZER,
          benchmark_policy_key: BENCHMARK,
          seed: SEED,
        }),
      );
    });
    const body = vi.mocked(submitRun).mock.calls[0]?.[0];
    expect(body).not.toHaveProperty('periods');
    expect(body?.position_sizer_parameters?.['capital_fraction']).toEqual({
      mode: 'manual',
      value: DEFAULT_CAPITAL_FRACTION,
    });
  });

  it('offers only saved versions to run, so the draft cannot be backtested', async () => {
    renderScreen(<ManualBuilderPage />, at);
    await userEvent.click(
      await screen.findByRole('tab', { name: new RegExp(`^${COPY_BUILDER.tabBacktest}`) }),
    );
    expect(
      await screen.findByRole('option', {
        name: COPY_BUILDER.versionLabel(SAVED_VERSION_NUMBER),
      }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('option', { name: COPY_BUILDER.versionLabel(DRAFT_VERSION_NUMBER) }),
    ).not.toBeInTheDocument();
  });
});
