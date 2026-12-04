/**
 * The searches of one strategy version, and the one being decided.
 *
 * A running search is re-read on the job poll interval, because the Search tab
 * and the gate both show progress that only the server knows. The detail stops
 * polling once every trial has a score: there is nothing left to change.
 */
import { useEffect, useRef } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { DEFAULT_PAGE_SIZE, FIRST_PAGE_OFFSET, JOB_POLL_INTERVAL_MS } from '@/constants/config';
import { isTerminalJobStatus, useJobStatus } from '@/hooks/use-job-status';
import { listSearches, readSearch } from '@/services/search-service';
import {
  confirmFit,
  startSearch,
  type ConfirmFitRequest,
  type StartSearchRequest,
} from '@/services/strategy-service';
import { STRATEGIES_KEY } from '@/hooks/use-strategies';
import type { SearchRunDetail, SearchRunSummary } from '@/types/domain';

export const SEARCHES_KEY = 'searches';

/**
 * A listed search carries no status and no job id, so "still running" is read
 * off the decision it has not reached yet: nothing recommended and not
 * abandoned means the server is still scoring it.
 */
export const isSearchRunning = (search: SearchRunSummary): boolean =>
  !search.abandoned_early &&
  (search.recommended_trial_id === null || search.recommended_trial_id === undefined);

/**
 * The list polls while any row on it is unfinished and stops when none is. The
 * job id of a started search lives in the page's state and does not survive a
 * reload, and a search can be started from another screen altogether - so the
 * list cannot wait to be told that something finished.
 */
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
    refetchInterval: (query) => {
      const page = query.state.data;
      if (page === undefined) return false;
      return page.items.some(isSearchRunning) ? JOB_POLL_INTERVAL_MS : false;
    },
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

/**
 * The job a search was queued as, watched until it stops.
 *
 * A search is finished the moment its job is, and the list that names it was
 * read before that - so the list is invalidated when this job is first seen in
 * a terminal state, and not on every poll after it. That is what refreshes the
 * tab without a reload; the list's own poll above is the fallback for a job
 * this screen never learned the id of.
 */
export const useSearchJob = (jobId: number | null) => {
  const queryClient = useQueryClient();
  const job = useJobStatus(jobId);
  const settledJobIdRef = useRef<number | null>(null);
  const status = job.data?.status;

  useEffect(() => {
    if (jobId === null || status === undefined) return;
    if (!isTerminalJobStatus(status)) {
      settledJobIdRef.current = null;
      return;
    }
    if (settledJobIdRef.current === jobId) return;
    settledJobIdRef.current = jobId;
    void queryClient.invalidateQueries({ queryKey: [SEARCHES_KEY] });
  }, [jobId, status, queryClient]);

  return job;
};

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
 * are stale afterwards.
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
