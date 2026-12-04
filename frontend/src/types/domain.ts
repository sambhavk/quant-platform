/**
 * The generated schema names the frontend actually uses.
 *
 * Aliases rather than hand-written duplicates: `api.ts` is generated from the
 * backend's own OpenAPI document, so a field that changes server-side breaks
 * the build here rather than at runtime.
 */
import type { components } from './api';

type Schemas = components['schemas'];

export type SymbolSummary = Schemas['SymbolSummaryResponse'];
export type SymbolRecord = Schemas['SymbolResponse'];
export type BarSeries = Schemas['BarSeriesResponse'];
export type BarFetchPlan = Schemas['BarFetchPlanResponse'];
export type PeriodSet = Schemas['PeriodSetResponse'];
export type PeriodWindow = Schemas['PeriodWindowResponse'];

export type CatalogEntry = Schemas['CatalogEntryResponse'];
export type ParameterSpec = Schemas['ParameterSpecResponse'];
export type IndicatorFrame = Schemas['IndicatorFrameResponse'];

export type IndicatorRegistryEntry = Schemas['IndicatorRegistryEntryResponse'];
export type IndicatorDetail = Schemas['IndicatorDetailResponse'];
export type IndicatorConfigVersion = Schemas['IndicatorConfigResponse'];
export type IndicatorStrategyUsage = Schemas['IndicatorUsageResponse'];

export type StrategyListRow = Schemas['StrategyListResponse'];
export type StrategyDetail = Schemas['StrategyDetailResponse'];
export type StrategyVersion = Schemas['StrategyVersionResponse'];
export type TrainedModel = Schemas['TrainedModelResponse'];
export type LabelThresholdPreview = Schemas['LabelThresholdPreviewResponse'];

export type SearchRunSummary = Schemas['SearchRunSummaryResponse'];
export type SearchRunDetail = Schemas['SearchRunDetailResponse'];
export type TrialRow = Schemas['TrialResponse'];

export type RunSummary = Schemas['RunSummaryResponse'];
export type RunDetail = Schemas['RunDetailResponse'];
export type EquityCurve = Schemas['EquityCurveResponse'];
export type TradeRow = Schemas['TradeResponse'];
export type RunComparison = Schemas['RunComparisonResponse'];
export type FrozenSimulationConfig = Schemas['FrozenSimulationConfig'];
export type BarQuality = Schemas['BarQualityResponse'];
export type BarCoverage = Schemas['BarCoverageResponse'];
export type BacktestSubmit = Schemas['BacktestSubmitRequest'];

export type JobRow = Schemas['JobResponse'];
export type JobAccepted = Schemas['JobAcceptedResponse'];

export type ArtifactStore = Schemas['ArtifactStoreResponse'];
export type ArtifactEntry = Schemas['ArtifactEntryResponse'];
export type RegistryConsistency = Schemas['RegistryConsistencyResponse'];
export type BarStorage = Schemas['BarStorageResponse'];
export type PlatformMetrics = Schemas['MetricsSummaryResponse'];

/**
 * The error body every refusal uses.
 *
 * Hand-written, and the one shape here that is: the backend raises these from
 * one exception handler rather than declaring them as a response model, so
 * they are not in the OpenAPI document to generate from.
 */
export interface ApiErrorBody {
  error_code: string;
  message: string;
  details?: Record<string, unknown> | null;
}

/** A page of anything, as every list endpoint returns it. */
export interface Page<TItem> {
  items: TItem[];
  total: number;
  limit: number;
  offset: number;
}
