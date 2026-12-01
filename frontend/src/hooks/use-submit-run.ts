/**
 * Submitting a backtest from a builder screen (S-8.6).
 *
 * The answer is a job, not a result, so the only thing to do on success is to
 * invalidate the run lists the new run will appear in once its job finishes.
 */
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { RUNS_KEY } from '@/hooks/use-runs';
import { submitRun } from '@/services/run-service';
import type { BacktestSubmit } from '@/types/domain';

export const useSubmitRun = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: BacktestSubmit) => submitRun(body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [RUNS_KEY] }),
  });
};
