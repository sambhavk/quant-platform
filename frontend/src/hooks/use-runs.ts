/**
 * The Runs list: its page, its filters and the selection that feeds Compare
 * (S-12.6, S-12.8, S-25.2 G-3).
 *
 * The selection is capped here rather than at the button, because the cap is
 * what Compare will accept: a fifth pick is refused before it can be made,
 * which is why the Compare button can be disabled with a reason instead of
 * the request failing.
 */
import { useCallback, useMemo, useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { DEFAULT_RUN_ORDER_KEY } from '@/constants/copy-runs';
import {
  DEFAULT_PAGE_SIZE,
  FIRST_PAGE_OFFSET,
  LIST_STALE_TIME_MS,
  MAX_COMPARISON_RUNS,
} from '@/constants/config';
import { listRuns } from '@/services/run-service';

export const RUNS_KEY = 'runs';

export interface RunFilters {
  strategyId: number | null;
  period: string | null;
  orderBy: string;
}

export const EMPTY_RUN_FILTERS: RunFilters = {
  strategyId: null,
  period: null,
  orderBy: DEFAULT_RUN_ORDER_KEY,
};

export const useRuns = (filters: RunFilters, offset: number = FIRST_PAGE_OFFSET) =>
  useQuery({
    queryKey: [RUNS_KEY, { ...filters, offset }],
    queryFn: () =>
      listRuns({
        limit: DEFAULT_PAGE_SIZE,
        offset,
        strategyId: filters.strategyId,
        period: filters.period,
        orderBy: filters.orderBy,
      }),
    staleTime: LIST_STALE_TIME_MS,
    /**
     * Paging keeps the page it has while the next one loads, so stepping
     * through the list moves the rows rather than replacing them with a
     * skeleton and back again.
     */
    placeholderData: keepPreviousData,
  });

export interface RunSelection {
  selectedIds: readonly number[];
  isSelected: (runId: number) => boolean;
  canSelectMore: boolean;
  toggle: (runId: number) => void;
  clear: () => void;
}

export const useRunSelection = (): RunSelection => {
  const [selectedIds, setSelectedIds] = useState<readonly number[]>([]);

  const toggle = useCallback((runId: number) => {
    setSelectedIds((current) => {
      if (current.includes(runId)) return current.filter((one) => one !== runId);
      if (current.length >= MAX_COMPARISON_RUNS) return current;
      return [...current, runId];
    });
  }, []);

  const clear = useCallback(() => {
    setSelectedIds([]);
  }, []);

  return useMemo(
    () => ({
      selectedIds,
      isSelected: (runId: number) => selectedIds.includes(runId),
      canSelectMore: selectedIds.length < MAX_COMPARISON_RUNS,
      toggle,
      clear,
    }),
    [selectedIds, toggle, clear],
  );
};
