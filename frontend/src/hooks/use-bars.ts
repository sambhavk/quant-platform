/** The stored closes a plot draws price from (S-8.2). */
import { useQuery } from '@tanstack/react-query';
import { QUERY_KEYS } from '@/constants/query-keys';
import { readBars, type BarWindow } from '@/services/market-data-service';

export const useBars = (window: BarWindow, isEnabled: boolean) =>
  useQuery({
    queryKey: [QUERY_KEYS.bars, window],
    enabled: isEnabled,
    queryFn: () => readBars(window),
  });
