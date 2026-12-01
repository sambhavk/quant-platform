/**
 * What a run of a saved version over a range would have to download first
 * (S-25.2 G-2).
 *
 * The version decides the warmup, so the plan is asked for by version id
 * rather than by a list of indicator configurations: the run form says how far
 * back the warmup reaches before anything is enqueued.
 */
import { useQuery } from '@tanstack/react-query';
import { planBarFetch } from '@/services/market-data-service';

const VERSION_PLAN_KEY = 'version-fetch-plan';

export interface VersionSpan {
  symbol: string;
  startDate: string;
  endDate: string;
  strategyVersionId: number;
}

export const useVersionFetchPlan = (span: VersionSpan, isEnabled: boolean) =>
  useQuery({
    queryKey: [VERSION_PLAN_KEY, span],
    enabled: isEnabled,
    queryFn: () =>
      planBarFetch({
        symbol: span.symbol,
        startDate: span.startDate,
        endDate: span.endDate,
        strategyVersionId: span.strategyVersionId,
      }),
  });
