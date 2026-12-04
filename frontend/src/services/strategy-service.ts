/** Strategies, their versions, and the jobs a version can start. */
import { ENDPOINTS } from '@/constants/endpoints';
import { request } from './api-client';
import type {
  JobAccepted,
  Page,
  StrategyDetail,
  StrategyListRow,
  LabelThresholdPreview,
  StrategyVersion,
  TrainedModel,
} from '@/types/domain';
import type { ManualRuleConfig, MlStrategyConfig } from '@/types/strategy-config';

export interface StrategyListQuery {
  limit: number;
  offset: number;
  kind?: string | undefined;
  includeArchived?: boolean | undefined;
}

export const listStrategies = (query: StrategyListQuery): Promise<Page<StrategyListRow>> =>
  request<Page<StrategyListRow>>(ENDPOINTS.strategies, {
    query: {
      limit: query.limit,
      offset: query.offset,
      kind: query.kind,
      include_archived: query.includeArchived,
    },
  });

export const readStrategy = (strategyId: number): Promise<StrategyDetail> =>
  request<StrategyDetail>(ENDPOINTS.strategyById(strategyId));

export const archiveStrategy = (strategyId: number): Promise<StrategyDetail> =>
  request<StrategyDetail>(ENDPOINTS.strategyArchive(strategyId), { method: 'POST' });

export interface StrategyPeriods {
  trainingStart?: string | undefined;
  trainingEnd?: string | undefined;
  validationStart?: string | undefined;
  validationEnd?: string | undefined;
}

export interface CreateStrategyRequest {
  name: string;
  kind: string;
  symbolId: number;
  seed?: number | undefined;
  config?: ManualRuleConfig | MlStrategyConfig | undefined;
  allowShort?: boolean | undefined;
  periods?: StrategyPeriods | undefined;
}

/**
 * A body with no `config` saves the strategy alone: that is the draft the list
 * shows as `draft_only`, and the version fields must be left out with it
 * (decision D-A).
 */
export const createStrategy = (create: CreateStrategyRequest): Promise<StrategyDetail> =>
  request<StrategyDetail>(ENDPOINTS.strategies, {
    method: 'POST',
    body: {
      name: create.name,
      kind: create.kind,
      symbol_id: create.symbolId,
      ...(create.config === undefined
        ? {}
        : {
            config: create.config,
            seed: create.seed,
            allow_short: create.allowShort ?? false,
            training_start: create.periods?.trainingStart ?? null,
            training_end: create.periods?.trainingEnd ?? null,
            validation_start: create.periods?.validationStart ?? null,
            validation_end: create.periods?.validationEnd ?? null,
          }),
    },
  });

export interface AddVersionRequest {
  strategyId: number;
  seed: number;
  config: ManualRuleConfig | MlStrategyConfig;
  allowShort?: boolean | undefined;
  periods?: StrategyPeriods | undefined;
}

/**
 * A version is immutable once written, so saving is always an add: the run
 * that used v3 keeps meaning what it meant.
 */
export const addStrategyVersion = (add: AddVersionRequest): Promise<StrategyVersion> =>
  request<StrategyVersion>(ENDPOINTS.strategyVersions(add.strategyId), {
    method: 'POST',
    body: {
      config: add.config,
      seed: add.seed,
      allow_short: add.allowShort ?? false,
      training_start: add.periods?.trainingStart ?? null,
      training_end: add.periods?.trainingEnd ?? null,
      validation_start: add.periods?.validationStart ?? null,
      validation_end: add.periods?.validationEnd ?? null,
    },
  });

export const listStrategyVersions = (strategyId: number): Promise<Page<StrategyVersion>> =>
  request<Page<StrategyVersion>>(ENDPOINTS.strategyVersions(strategyId));

export const readTrainedModel = (
  strategyId: number,
  versionId: number,
): Promise<TrainedModel> =>
  request<TrainedModel>(ENDPOINTS.strategyVersionModel(strategyId, versionId));

/**
 * What a label builder's quantiles resolve to over a training window.
 *
 * Every field is optional: left out, the server answers for the version's own
 * stored values, which is what the panel asks for before anything is typed.
 */
export interface LabelThresholdPreviewQuery {
  strategyId: number;
  versionId: number;
  forwardDays?: number | undefined;
  buyQuantile?: number | undefined;
  sellQuantile?: number | undefined;
  trainingStart?: string | undefined;
  trainingEnd?: string | undefined;
}

export const readLabelThresholdPreview = (
  preview: LabelThresholdPreviewQuery,
): Promise<LabelThresholdPreview> =>
  request<LabelThresholdPreview>(
    ENDPOINTS.strategyVersionLabelPreview(preview.strategyId, preview.versionId),
    {
      query: {
        forward_days: preview.forwardDays,
        buy_quantile: preview.buyQuantile,
        sell_quantile: preview.sellQuantile,
        training_start: preview.trainingStart,
        training_end: preview.trainingEnd,
      },
    },
  );

export interface StartSearchRequest {
  strategyId: number;
  versionId: number;
  objectiveKey?: string | undefined;
  searchKey?: string | undefined;
  /**
   * The values to vary over, one list per hyperparameter the method searches.
   * Left out, the method's own candidate lists stand: the request says what to
   * change rather than restating the whole grid.
   */
  candidateGrid?: Record<string, number[]> | undefined;
}

export const startSearch = (start: StartSearchRequest): Promise<JobAccepted> =>
  request<JobAccepted>(ENDPOINTS.strategyVersionSearch(start.strategyId, start.versionId), {
    method: 'POST',
    body: {
      objective_key: start.objectiveKey ?? null,
      search_key: start.searchKey ?? null,
      candidate_grid: start.candidateGrid ?? null,
    },
  });

export interface ConfirmFitRequest {
  strategyId: number;
  versionId: number;
  searchRunId?: number | undefined;
  trialId?: number | undefined;
  hyperparameters?: Record<string, { mode: 'manual'; value: number }> | undefined;
  fittedOn: string;
  runTestPeriodAfter: boolean;
  testStart?: string | undefined;
  testEnd?: string | undefined;
}

/**
 * The gate's one button: confirm, refit and run the test period. The window
 * travels with the confirmation because the test period belongs to the run
 * and not to the version.
 */
export const confirmFit = (confirm: ConfirmFitRequest): Promise<JobAccepted> =>
  request<JobAccepted>(ENDPOINTS.strategyVersionFit(confirm.strategyId, confirm.versionId), {
    method: 'POST',
    body: {
      search_run_id: confirm.searchRunId ?? null,
      trial_id: confirm.trialId ?? null,
      hyperparameters: confirm.hyperparameters ?? null,
      fitted_on: confirm.fittedOn,
      run_test_period_after: confirm.runTestPeriodAfter,
      test_start: confirm.testStart ?? null,
      test_end: confirm.testEnd ?? null,
    },
  });
