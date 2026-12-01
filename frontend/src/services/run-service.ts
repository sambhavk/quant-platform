/**
 * The run endpoints (S-8.6, S-25.2 G-3 and G-4).
 *
 * One function per endpoint and no logic: the list already carries the
 * strategy's name, kind, version and symbol, so nothing here resolves a
 * version id, and the export is a URL rather than a request because the
 * browser downloads it itself.
 */
import { ENDPOINTS } from '@/constants/endpoints';
import { downloadUrl, request } from './api-client';
import type {
  BacktestSubmit,
  EquityCurve,
  JobAccepted,
  Page,
  RunDetail,
  RunSummary,
  TradeRow,
} from '@/types/domain';

export interface RunListQuery {
  limit: number;
  offset: number;
  strategyId?: number | null;
  period?: string | null;
  orderBy: string;
}

export interface PageQuery {
  limit: number;
  offset: number;
}

export const listRuns = (query: RunListQuery): Promise<Page<RunSummary>> =>
  request<Page<RunSummary>>(ENDPOINTS.runs, {
    query: {
      limit: query.limit,
      offset: query.offset,
      strategy_id: query.strategyId,
      period: query.period,
      order_by: query.orderBy,
    },
  });

export const readRun = (runId: number): Promise<RunDetail> =>
  request<RunDetail>(ENDPOINTS.runById(runId));

export const readEquityCurve = (runId: number): Promise<EquityCurve> =>
  request<EquityCurve>(ENDPOINTS.runEquityCurve(runId));

export const listRunTrades = (runId: number, query: PageQuery): Promise<Page<TradeRow>> =>
  request<Page<TradeRow>>(ENDPOINTS.runTrades(runId), {
    query: { limit: query.limit, offset: query.offset },
  });

/** A direct download link, for an anchor the browser follows itself (S-14). */
export const runExportUrl = (runId: number, dataset: string, format: string): string =>
  downloadUrl(ENDPOINTS.runExport(runId), { dataset, format });

export const submitRun = (body: BacktestSubmit): Promise<JobAccepted> =>
  request<JobAccepted>(ENDPOINTS.runs, { method: 'POST', body });
