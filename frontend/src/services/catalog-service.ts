/**
 * Every registry the UI offers as a dropdown (S-12.0, R-18).
 *
 * One function for every catalog, because the registry name is the only thing
 * that differs: registering a new implementation on the backend makes it
 * selectable with no change here (AC-ext-5).
 */
import { ENDPOINTS } from '@/constants/endpoints';
import { request } from './api-client';
import type { CatalogEntry, IndicatorFrame, Page } from '@/types/domain';

export type CatalogRegistry =
  | 'exchanges'
  | 'timeframes'
  | 'vendors'
  | 'indicators'
  | 'learners'
  | 'label-builders'
  | 'rule-operators'
  | 'cost-models'
  | 'impact-models'
  | 'position-sizers'
  | 'benchmark-policies'
  | 'metrics'
  | 'strategy-kinds'
  | 'search-methods';

export const listCatalog = (registry: CatalogRegistry): Promise<Page<CatalogEntry>> =>
  request<Page<CatalogEntry>>(ENDPOINTS.catalog(registry));

export interface IndicatorPreviewRequest {
  symbol: string;
  startDate: string;
  endDate: string;
  indicatorConfigIds: number[];
}

/**
 * The frame a plot draws. The configurations are named by id, so a preview
 * shows exactly what a strategy pinned to them would see (S-25.2 G-1).
 */
export const previewIndicators = (preview: IndicatorPreviewRequest): Promise<IndicatorFrame> =>
  request<IndicatorFrame>(ENDPOINTS.catalogIndicatorPreview, {
    method: 'POST',
    body: {
      symbol: preview.symbol,
      start_date: preview.startDate,
      end_date: preview.endDate,
      indicator_config_ids: preview.indicatorConfigIds,
    },
  });
