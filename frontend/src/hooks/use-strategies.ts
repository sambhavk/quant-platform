/** The Strategies table, and the writes that change it (S-8.5, G-3). */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { DEFAULT_PAGE_SIZE, FIRST_PAGE_OFFSET } from '@/constants/config';
import {
  addStrategyVersion,
  archiveStrategy,
  createStrategy,
  listStrategies,
  readStrategy,
  type AddVersionRequest,
  type CreateStrategyRequest,
} from '@/services/strategy-service';

export const STRATEGIES_KEY = 'strategies';

export interface StrategyFilter {
  kind?: string | undefined;
  includeArchived?: boolean | undefined;
}

export const useStrategies = (filter: StrategyFilter = {}) =>
  useQuery({
    queryKey: [STRATEGIES_KEY, filter],
    queryFn: () =>
      listStrategies({
        limit: DEFAULT_PAGE_SIZE,
        offset: FIRST_PAGE_OFFSET,
        kind: filter.kind,
        includeArchived: filter.includeArchived,
      }),
  });

export const useStrategy = (strategyId: number | null) =>
  useQuery({
    queryKey: [STRATEGIES_KEY, strategyId],
    enabled: strategyId !== null,
    queryFn: () => readStrategy(strategyId ?? 0),
  });

export const useCreateStrategy = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (create: CreateStrategyRequest) => createStrategy(create),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [STRATEGIES_KEY] }),
  });
};

export const useAddStrategyVersion = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (add: AddVersionRequest) => addStrategyVersion(add),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [STRATEGIES_KEY] }),
  });
};

export const useArchiveStrategy = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (strategyId: number) => archiveStrategy(strategyId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [STRATEGIES_KEY] }),
  });
};
