/**
 * The searches of one strategy version, and the one being decided (S-12.9).
 *
 * A running search is re-read on the job poll interval, because the Search tab
 * and the gate both show progress that only the server knows. The detail stops
 * polling once every trial has a score: there is nothing left to change.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { DEFAULT_PAGE_SIZE, FIRST_PAGE_OFFSET, JOB_POLL_INTERVAL_MS } from '@/constants/config';
import { listSearches, readSearch } from '@/services/search-service';
import {
  confirmFit,
  startSearch,
  type ConfirmFitRequest,
  type StartSearchRequest,
} from '@/services/strategy-service';
import { STRATEGIES_KEY } from '@/hooks/use-strategies';
import type { SearchRunDetail } from '@/types/domain';

export const SEARCHES_KEY = 'searches';

export const useVersionSearches = (strategyVersionId: number | null) =>
  useQuery({
    queryKey: [SEARCHES_KEY, { strategyVersionId }],
    enabled: strategyVersionId !== null,
    queryFn: () =>
      listSearches({
        limit: DEFAULT_PAGE_SIZE,
        offset: FIRST_PAGE_OFFSET,
        strategyVersionId,
      }),
  });

/** A search is still working while any trial has no mean score yet. */
export const isSearchScoring = (detail: SearchRunDetail): boolean =>
  detail.trials.length < detail.candidate_count ||
  detail.trials.some((trial) => trial.objective_mean === null);

export const useSearch = (searchRunId: number | null) =>
  useQuery({
    queryKey: [SEARCHES_KEY, searchRunId],
    enabled: searchRunId !== null,
    queryFn: () => readSearch(searchRunId ?? FIRST_PAGE_OFFSET),
    refetchInterval: (query) => {
      const detail = query.state.data;
      return detail !== undefined && isSearchScoring(detail) ? JOB_POLL_INTERVAL_MS : false;
    },
  });

export const useStartSearch = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (start: StartSearchRequest) => startSearch(start),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [SEARCHES_KEY] }),
  });
};

/**
 * Confirming is the one write that changes what a version can do: it writes
 * the model and unseals the test period, so both the strategy and the search
 * are stale afterwards (S-6.24, S-25.2 G-5).
 */
export const useConfirmFit = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (confirm: ConfirmFitRequest) => confirmFit(confirm),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: [SEARCHES_KEY] });
      void queryClient.invalidateQueries({ queryKey: [STRATEGIES_KEY] });
    },
  });
};
