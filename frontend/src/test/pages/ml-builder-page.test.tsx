/**
 * The ML builder's Periods tab, on a boundary the exchange was shut for.
 *
 * `ERR_PERIOD_NOT_TRADING_DAY` names the boundary it refused, so the refusal
 * belongs at the date input that holds it: the generic card alone reads as a
 * missing calendar on a screen that has just said every session is stored.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, screen, waitFor } from '@testing-library/react';
import { renderScreen } from '@/test/render-screen';
import { COPY_ML } from '@/constants/copy-ml';
import { ROUTES } from '@/constants/routes';
import { SPLIT_KEY } from '@/constants/config';
import {
  ERR_PERIOD_NOT_TRADING_DAY,
  periodBoundMessagesOf,
} from '@/constants/period-bound-error';
import { ApiError } from '@/services/api-error';
import { MlBuilderPage } from '@/pages/ml-builder-page';
import {
  readLabelThresholdPreview,
  readStrategy,
  readTrainedModel,
} from '@/services/strategy-service';
import { listSearches } from '@/services/search-service';
import { listRuns } from '@/services/run-service';
import { listCatalog, type CatalogRegistry } from '@/services/catalog-service';
import { listIndicators } from '@/services/indicator-service';
import { listSymbols } from '@/services/symbol-service';
import { planBarFetch, planPeriodSet } from '@/services/market-data-service';
import type { CatalogEntry, Page, StrategyDetail, StrategyVersion } from '@/types/domain';

vi.mock('@/services/strategy-service', () => ({
  listStrategies: vi.fn(),
  readStrategy: vi.fn(),
  archiveStrategy: vi.fn(),
  createStrategy: vi.fn(),
  addStrategyVersion: vi.fn(),
  listStrategyVersions: vi.fn(),
  readTrainedModel: vi.fn(),
  readLabelThresholdPreview: vi.fn(),
  startSearch: vi.fn(),
  confirmFit: vi.fn(),
}));
vi.mock('@/services/search-service', () => ({ listSearches: vi.fn(), readSearch: vi.fn() }));
vi.mock('@/services/job-service', () => ({
  listJobs: vi.fn(),
  readJob: vi.fn(),
  cancelJob: vi.fn(),
  retryJob: vi.fn(),
  clearFinishedJobs: vi.fn(),
}));
vi.mock('@/services/run-service', () => ({
  listRuns: vi.fn(),
  readRun: vi.fn(),
  readEquityCurve: vi.fn(),
  listRunTrades: vi.fn(),
  runExportUrl: vi.fn(),
  submitRun: vi.fn(),
}));
vi.mock('@/services/catalog-service', () => ({
  listCatalog: vi.fn(),
  previewIndicators: vi.fn(),
}));
vi.mock('@/services/indicator-service', () => ({
  listIndicators: vi.fn(),
  readIndicator: vi.fn(),
  listIndicatorVersions: vi.fn(),
  listIndicatorStrategies: vi.fn(),
  saveIndicatorVersion: vi.fn(),
  deleteIndicatorVersion: vi.fn(),
}));
vi.mock('@/services/symbol-service', () => ({
  listSymbols: vi.fn(),
  resolveSymbol: vi.fn(),
  deleteSymbol: vi.fn(),
}));
vi.mock('@/services/market-data-service', () => ({
  DAILY_TIMEFRAME: '1d',
  readBars: vi.fn(),
  planBarFetch: vi.fn(),
  planPeriodSet: vi.fn(),
  syncBars: vi.fn(),
  deleteBars: vi.fn(),
  barsCsvUrl: vi.fn(),
}));

const STRATEGY_ID = 7;
const VERSION_ID = 31;
const VERSION_NUMBER = 3;
const SEED = 1337;
const SYMBOL = 'RELIANCE';
const EXCHANGE_KEY = 'nse';
const PAGE_SIZE = 50;
const FIRST_SESSION = '2017-01-02';
const LAST_SESSION = '2023-06-30';
const TRAINING_END = '2022-12-31';
const VALIDATION_END = '2023-03-31';
const NEAREST_SESSION = '2022-12-30';
const UNPROCESSABLE = 422;
const NOT_FOUND = 404;

const pageOf = <TItem,>(items: TItem[]): Page<TItem> => ({
  items,
  total: items.length,
  limit: PAGE_SIZE,
  offset: 0,
});

const savedVersion = (): StrategyVersion => ({
  id: VERSION_ID,
  strategy_id: STRATEGY_ID,
  version_number: VERSION_NUMBER,
  config: { learner_key: 'decision_tree' },
  resolved_parameters: {},
  seed: SEED,
  allow_short: false,
  config_schema_version: 1,
  training_start: FIRST_SESSION,
  training_end: TRAINING_END,
  validation_start: null,
  validation_end: VALIDATION_END,
  created_at: '2024-01-01T00:00:00Z',
});

const strategyDetail = (): StrategyDetail => ({
  id: STRATEGY_ID,
  name: 'Mean reversion, learned',
  kind: 'ml',
  symbol_id: 1,
  symbol: SYMBOL,
  exchange_key: EXCHANGE_KEY,
  current_version_id: VERSION_ID,
  current_version: savedVersion(),
  versions: [savedVersion()],
});

/**
 * The builder waits on the ML kind's served config defaults before it opens the
 * form, because the draft's minimum confidence starts from them rather than
 * from a number kept in the frontend. Every test here needs them served.
 */
const ML_KIND_ENTRY: CatalogEntry = {
  key: 'ml',
  label: 'Machine learning',
  parameters: [],
  extra: {
    requires_training: true,
    config_defaults: { minimum_confidence: 0.7, minimum_holding_days: 5 },
  },
};

const catalogFor = (registry: CatalogRegistry): Promise<Page<CatalogEntry>> =>
  Promise.resolve(pageOf(registry === 'strategy-kinds' ? [ML_KIND_ENTRY] : []));

const notTradingDayError = (details: Record<string, unknown>) =>
  new ApiError(UNPROCESSABLE, {
    error_code: ERR_PERIOD_NOT_TRADING_DAY,
    message: 'A period boundary falls on a date the exchange was not open.',
    details,
  });

const at = { path: ROUTES.buildMl, at: `/strategies/${String(STRATEGY_ID)}/ml` };

/**
 * The preview is only asked for once the window has both edges, and a version
 * stores no last session, so the span is completed the way a person does it.
 */
const nameTheLastSession = () => {
  fireEvent.change(screen.getByLabelText(COPY_ML.periods.lastSessionLabel), {
    target: { value: LAST_SESSION },
  });
};

describe('MlBuilderPage periods tab', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(readStrategy).mockResolvedValue(strategyDetail());
    vi.mocked(listRuns).mockResolvedValue(pageOf([]));
    vi.mocked(listSearches).mockResolvedValue(pageOf([]));
    vi.mocked(listCatalog).mockImplementation(catalogFor);
    vi.mocked(listIndicators).mockResolvedValue(pageOf([]));
    vi.mocked(listSymbols).mockResolvedValue(pageOf([]));
    vi.mocked(readLabelThresholdPreview).mockRejectedValue(
      new Error('no label preview in this test'),
    );
    vi.mocked(planBarFetch).mockRejectedValue(new Error('no plan in this test'));
    vi.mocked(readTrainedModel).mockRejectedValue(
      new ApiError(NOT_FOUND, { error_code: 'ERR_MODEL_NOT_FOUND', message: 'No model.' }),
    );
    vi.mocked(planPeriodSet).mockRejectedValue(
      notTradingDayError({
        bound: 'training_end',
        date: TRAINING_END,
        exchange_key: EXCHANGE_KEY,
        reason: 'not_a_trading_session',
        nearest_session: NEAREST_SESSION,
      }),
    );
  });

  it('opens a saved version as a custom split', async () => {
    renderScreen(<MlBuilderPage />, at);
    const split = await screen.findByLabelText(COPY_ML.periods.splitLabel);
    expect(split).toHaveValue(SPLIT_KEY.custom);
    expect(screen.getByLabelText(COPY_ML.periods.trainingEndLabel)).toHaveValue(TRAINING_END);
  });

  it('names the nearest session at the training boundary the exchange was shut for', async () => {
    renderScreen(<MlBuilderPage />, at);
    await screen.findByLabelText(COPY_ML.periods.trainingEndLabel);
    nameTheLastSession();

    await waitFor(() => {
      expect(
        screen.getByText(
          COPY_ML.periods.boundNotASession(
            COPY_ML.periods.trainingEndLabel,
            TRAINING_END,
            NEAREST_SESSION,
          ),
        ),
      ).toBeInTheDocument();
    });
    expect(screen.getByLabelText(COPY_ML.periods.trainingEndLabel)).toHaveAttribute(
      'aria-invalid',
      'true',
    );
    expect(screen.getByLabelText(COPY_ML.periods.validationEndLabel)).toHaveAttribute(
      'aria-invalid',
      'false',
    );
  });

  it('says a validation boundary outside the window is out of range', async () => {
    vi.mocked(planPeriodSet).mockRejectedValue(
      notTradingDayError({
        bound: 'validation_end',
        date: VALIDATION_END,
        exchange_key: EXCHANGE_KEY,
        reason: 'outside_the_window',
      }),
    );
    renderScreen(<MlBuilderPage />, at);
    await screen.findByLabelText(COPY_ML.periods.validationEndLabel);
    nameTheLastSession();

    await waitFor(() => {
      expect(
        screen.getByText(
          COPY_ML.periods.boundOutsideWindow(
            COPY_ML.periods.validationEndLabel,
            VALIDATION_END,
          ),
        ),
      ).toBeInTheDocument();
    });
    expect(screen.getByLabelText(COPY_ML.periods.validationEndLabel)).toHaveAttribute(
      'aria-invalid',
      'true',
    );
  });

  it('marks no field when the refusal is a different one', async () => {
    vi.mocked(planPeriodSet).mockRejectedValue(
      new ApiError(UNPROCESSABLE, {
        error_code: 'ERR_BARS_MISSING',
        message: 'No bars are stored for this range.',
      }),
    );
    renderScreen(<MlBuilderPage />, at);
    await screen.findByLabelText(COPY_ML.periods.trainingEndLabel);
    nameTheLastSession();

    await waitFor(() => {
      expect(screen.getAllByText('ERR_BARS_MISSING').length).toBeGreaterThan(0);
    });
    expect(screen.getByLabelText(COPY_ML.periods.trainingEndLabel)).toHaveAttribute(
      'aria-invalid',
      'false',
    );
    expect(screen.getByLabelText(COPY_ML.periods.validationEndLabel)).toHaveAttribute(
      'aria-invalid',
      'false',
    );
  });

  it('bounds both cuts by the window that was typed above', async () => {
    renderScreen(<MlBuilderPage />, at);
    const trainingEnd = await screen.findByLabelText(COPY_ML.periods.trainingEndLabel);
    nameTheLastSession();
    expect(trainingEnd).toHaveAttribute('min', FIRST_SESSION);
    expect(trainingEnd).toHaveAttribute('max', LAST_SESSION);
  });
});

describe('periodBoundMessagesOf', () => {
  it('maps a bound the screen does not offer to no message', () => {
    expect(
      periodBoundMessagesOf(
        notTradingDayError({
          bound: 'start_date',
          date: TRAINING_END,
          reason: 'outside_the_window',
        }),
      ),
    ).toEqual({ trainingEnd: undefined, validationEnd: undefined });
  });

  it('maps a refusal with no details to no message', () => {
    expect(periodBoundMessagesOf(notTradingDayError({}))).toEqual({
      trainingEnd: undefined,
      validationEnd: undefined,
    });
  });

  it('maps a shut session with no nearest session to no message', () => {
    expect(
      periodBoundMessagesOf(
        notTradingDayError({
          bound: 'training_end',
          date: TRAINING_END,
          reason: 'not_a_trading_session',
        }),
      ),
    ).toEqual({ trainingEnd: undefined, validationEnd: undefined });
  });

  it('maps something that is not an ApiError to no message', () => {
    expect(periodBoundMessagesOf(new Error('offline'))).toEqual({
      trainingEnd: undefined,
      validationEnd: undefined,
    });
  });

  it('reads an unexpected reason as no message', () => {
    expect(
      periodBoundMessagesOf(
        notTradingDayError({ bound: 'training_end', date: TRAINING_END, reason: 'unknown' }),
      ),
    ).toEqual({ trainingEnd: undefined, validationEnd: undefined });
  });
});
