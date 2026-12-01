/**
 * What the stored bars cost per ticker, and deleting a ticker's bars
 * (S-25.2 G-8).
 *
 * Deleting invalidates this list rather than removing the row by hand: the
 * backend refuses a ticker a strategy still names, so only the server knows
 * whether the row is gone.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { DEFAULT_PAGE_SIZE, FIRST_PAGE_OFFSET } from '@/constants/config';
import { QUERY_KEYS } from '@/constants/query-keys';
import { deleteBars } from '@/services/market-data-service';
import { listBarStorage } from '@/services/system-service';

export const useBarStorage = () =>
  useQuery({
    queryKey: [QUERY_KEYS.barStorage],
    queryFn: () => listBarStorage({ limit: DEFAULT_PAGE_SIZE, offset: FIRST_PAGE_OFFSET }),
  });

export const useDeleteBars = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (symbol: string) => deleteBars(symbol),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.barStorage] });
    },
  });
};
