/** The two to four curves and metric columns the Compare screen draws (S-12.8). */
import { useQuery } from '@tanstack/react-query';
import { readRunComparison, type RunComparisonQuery } from '@/services/run-comparison-service';

const RUN_COMPARISON_KEY = 'run-comparison';

export const useRunComparison = (query: RunComparisonQuery, isEnabled: boolean) =>
  useQuery({
    queryKey: [RUN_COMPARISON_KEY, query],
    enabled: isEnabled,
    queryFn: () => readRunComparison(query),
  });
