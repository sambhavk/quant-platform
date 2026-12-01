/** Bars, the fetch plan, the split preview and the sync jobs (S-8.2, G-2, G-4). */
import { ENDPOINTS } from '@/constants/endpoints';
import { downloadUrl, request, requestNoContent } from './api-client';
import type { BarFetchPlan, BarSeries, JobAccepted, PeriodSet } from '@/types/domain';

export const DAILY_TIMEFRAME = '1d';

export interface BarWindow {
  symbol: string;
  startDate: string;
  endDate: string;
}

export const readBars = (window: BarWindow): Promise<BarSeries> =>
  request<BarSeries>(ENDPOINTS.bars, {
    query: { symbol: window.symbol, start_date: window.startDate, end_date: window.endDate },
  });

export interface FetchPlanRequest extends BarWindow {
  indicatorConfigIds?: number[] | undefined;
  strategyVersionId?: number | undefined;
}

/**
 * The preflight both the plot and the run forms read before enqueueing
 * anything: how far back the warmup reaches, how much is stored and whether a
 * fetch is needed at all (S-25.2 G-2).
 */
export const planBarFetch = (plan: FetchPlanRequest): Promise<BarFetchPlan> =>
  request<BarFetchPlan>(ENDPOINTS.barFetchPlan, {
    method: 'POST',
    body: {
      symbol: plan.symbol,
      timeframe: DAILY_TIMEFRAME,
      start_date: plan.startDate,
      end_date: plan.endDate,
      indicator_config_ids: plan.indicatorConfigIds ?? null,
      strategy_version_id: plan.strategyVersionId ?? null,
    },
  });

export interface PeriodSetRequest extends BarWindow {
  splitKey: string;
  trainingEnd?: string | undefined;
  validationEnd?: string | undefined;
}

export const planPeriodSet = (periods: PeriodSetRequest): Promise<PeriodSet> =>
  request<PeriodSet>(ENDPOINTS.periodSet, {
    method: 'POST',
    body: {
      symbol: periods.symbol,
      timeframe: DAILY_TIMEFRAME,
      start_date: periods.startDate,
      end_date: periods.endDate,
      split_key: periods.splitKey,
      training_end: periods.trainingEnd ?? null,
      validation_end: periods.validationEnd ?? null,
    },
  });

export const syncBars = (
  symbolIds: number[],
  window: Omit<BarWindow, 'symbol'>,
): Promise<JobAccepted> =>
  request<JobAccepted>(ENDPOINTS.marketDataSync, {
    method: 'POST',
    body: { symbol_ids: symbolIds, start_date: window.startDate, end_date: window.endDate },
  });

export const deleteBars = (symbol: string): Promise<void> =>
  requestNoContent(ENDPOINTS.bars, { method: 'DELETE', query: { symbol } });

export const barsCsvUrl = (window: BarWindow): string =>
  downloadUrl(ENDPOINTS.bars, {
    symbol: window.symbol,
    start_date: window.startDate,
    end_date: window.endDate,
  });
