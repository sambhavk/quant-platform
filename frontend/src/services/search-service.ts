/** Hyperparameter searches and the trials they scored (S-8.5, S-12.9). */
import { ENDPOINTS } from '@/constants/endpoints';
import { request } from './api-client';
import type { Page, SearchRunDetail, SearchRunSummary } from '@/types/domain';

export interface SearchListQuery {
  limit: number;
  offset: number;
  strategyVersionId?: number | null;
}

export const listSearches = (query: SearchListQuery): Promise<Page<SearchRunSummary>> =>
  request<Page<SearchRunSummary>>(ENDPOINTS.searches, {
    query: {
      limit: query.limit,
      offset: query.offset,
      strategy_version_id: query.strategyVersionId,
    },
  });

/** The detail carries the trials, so the gate reads one thing and not two. */
export const readSearch = (searchRunId: number): Promise<SearchRunDetail> =>
  request<SearchRunDetail>(ENDPOINTS.searchById(searchRunId));
