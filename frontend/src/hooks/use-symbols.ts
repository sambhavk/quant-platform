/** The Tickers table's rows, and resolving a ticker the person typed. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { QUERY_KEYS } from '@/constants/query-keys';
import { DEFAULT_PAGE_SIZE, FIRST_PAGE_OFFSET } from '@/constants/config';
import { listSymbols, resolveSymbol } from '@/services/symbol-service';
import type { SymbolRecord } from '@/types/domain';

export const useSymbols = (search?: string) =>
  useQuery({
    queryKey: [QUERY_KEYS.symbols, { search: search ?? null }],
    queryFn: () => listSymbols({ limit: DEFAULT_PAGE_SIZE, offset: FIRST_PAGE_OFFSET, search }),
  });

/**
 * Resolving writes a row the Tickers table shows, so the list is invalidated
 * on success rather than the new row being pushed in by hand: the server
 * decides what the row says.
 */
export const useResolveSymbol = (onResolved?: (record: SymbolRecord) => void) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (symbol: string) => resolveSymbol(symbol),
    onSuccess: async (record) => {
      await queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.symbols] });
      onResolved?.(record);
    },
  });
};
