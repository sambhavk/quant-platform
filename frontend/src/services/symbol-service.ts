/** The symbol universe (S-8.2, S-25.2 G-2, G-3). */
import { ENDPOINTS } from '@/constants/endpoints';
import { request, requestNoContent } from './api-client';
import type { Page, SymbolRecord, SymbolSummary } from '@/types/domain';

export interface SymbolListQuery {
  limit: number;
  offset: number;
  search?: string | undefined;
  isActive?: boolean | undefined;
}

export const listSymbols = (query: SymbolListQuery): Promise<Page<SymbolSummary>> =>
  request<Page<SymbolSummary>>(ENDPOINTS.symbols, {
    query: {
      limit: query.limit,
      offset: query.offset,
      search: query.search,
      is_active: query.isActive,
    },
  });

/**
 * Resolution is idempotent and answers 200: a ticker already in the universe
 * is returned as it stands, which is why every screen may call it on first use
 * of a symbol (S-25.2 G-2).
 */
export const resolveSymbol = (symbol: string): Promise<SymbolRecord> =>
  request<SymbolRecord>(ENDPOINTS.symbolResolve, { method: 'POST', body: { symbol } });

export const deleteSymbol = (symbolId: number): Promise<void> =>
  requestNoContent(ENDPOINTS.symbolById(symbolId), { method: 'DELETE' });
