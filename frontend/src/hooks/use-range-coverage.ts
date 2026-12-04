/**
 * How much data a plain date range amounts to, before any split is applied.
 *
 * Both the ML builder's draft span and a saved version's already-planned range
 * need the same answer, so the question is asked about the range alone: no
 * version and no indicator configurations, which is what makes the answer the
 * range's own total rather than a run's.
 */
import { useQuery } from '@tanstack/react-query';
import { EMPTY_KEY } from '@/hooks/use-backtest-form';
import { planBarFetch } from '@/services/market-data-service';

const RANGE_COVERAGE_KEY = 'range-coverage';

export interface CoverageRange {
  symbol: string | null;
  startDate: string;
  endDate: string;
}

/** Whether the coverage plan can be asked for at all. */
export const isCoverageRangeReady = (range: CoverageRange): boolean =>
  range.symbol !== null &&
  range.symbol !== EMPTY_KEY &&
  range.startDate !== EMPTY_KEY &&
  range.endDate !== EMPTY_KEY;

export const useRangeCoverage = (range: CoverageRange) =>
  useQuery({
    queryKey: [RANGE_COVERAGE_KEY, range],
    enabled: isCoverageRangeReady(range),
    queryFn: () =>
      planBarFetch({
        symbol: range.symbol ?? EMPTY_KEY,
        startDate: range.startDate,
        endDate: range.endDate,
      }),
  });
