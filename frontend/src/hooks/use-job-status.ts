/**
 * Jobs: one job re-read while it runs, the Jobs screen's page of them, and
 * the three commands either can issue (S-12.6, S-25.2 G-6).
 *
 * A poll stops the moment nothing on the screen is still moving rather than
 * on a timer: a terminal job never changes again, so a further read could only
 * answer the same thing.
 */
import { useEffect, useRef } from 'react';
import { skipToken, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  DEFAULT_PAGE_SIZE,
  FIRST_PAGE_OFFSET,
  JOB_POLL_INTERVAL_MS,
  TERMINAL_JOB_STATUSES,
} from '@/constants/config';
import {
  cancelJob,
  clearFinishedJobs,
  listJobs,
  readJob,
  retryJob,
} from '@/services/job-service';
import { RUNS_KEY } from './use-runs';
import type { JobRow, Page } from '@/types/domain';

export const JOBS_KEY = 'jobs';
export const JOB_LIST_KEY = 'job-list';

const TRIALS_DONE = 'trials_done';
const TRIALS_TOTAL = 'trials_total';
const FITS_DONE = 'fits_done';
const FITS_TOTAL = 'fits_total';

export interface JobCounterPair {
  done: number;
  total: number;
}

export interface JobProgressCounters {
  trials: JobCounterPair | null;
  fits: JobCounterPair | null;
}

export interface JobListFilters {
  status?: string | undefined;
  jobType?: string | undefined;
}

export const isTerminalJobStatus = (status: string): boolean =>
  (TERMINAL_JOB_STATUSES as readonly string[]).includes(status);

const counterPair = (
  detail: Record<string, unknown>,
  doneKey: string,
  totalKey: string,
): JobCounterPair | null => {
  const done = detail[doneKey];
  const total = detail[totalKey];
  if (typeof done !== 'number' || typeof total !== 'number') return null;
  return { done, total };
};

/**
 * `progress_detail` is an open object on the wire, so the two pairs a search
 * reports are read out by name and anything else is ignored rather than
 * printed as a raw key.
 */
export const progressCountersOf = (job: JobRow): JobProgressCounters | null => {
  const detail = job.progress_detail;
  if (detail === null || detail === undefined) return null;
  const trials = counterPair(detail, TRIALS_DONE, TRIALS_TOTAL);
  const fits = counterPair(detail, FITS_DONE, FITS_TOTAL);
  if (trials === null && fits === null) return null;
  return { trials, fits };
};

/**
 * One job, polled until it stops.
 *
 * A finished backtest job is the moment its run row exists, and the Runs list
 * was read before that - so the list is invalidated when this job is first
 * seen in a terminal state, and not on every poll after it.
 *
 * A retry puts the same job back to `queued`, so seeing it unfinished again
 * arms the next settle: without that, the run a retry produced would be
 * missing from the list until something else re-read it.
 */
export const useJobStatus = (jobId: number | null) => {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: [JOBS_KEY, jobId],
    queryFn: jobId === null ? skipToken : () => readJob(jobId),
    refetchInterval: (polled) => {
      const job = polled.state.data;
      if (job === undefined) return false;
      return isTerminalJobStatus(job.status) ? false : JOB_POLL_INTERVAL_MS;
    },
  });

  const settledJobIdRef = useRef<number | null>(null);
  const status = query.data?.status;
  useEffect(() => {
    if (jobId === null || status === undefined) return;
    if (!isTerminalJobStatus(status)) {
      settledJobIdRef.current = null;
      return;
    }
    if (settledJobIdRef.current === jobId) return;
    settledJobIdRef.current = jobId;
    void queryClient.invalidateQueries({ queryKey: [RUNS_KEY] });
  }, [jobId, status, queryClient]);

  return query;
};

/** The Jobs screen's page, polled while any row on it is still unfinished. */
export const useJobList = (filters: JobListFilters = {}) =>
  useQuery({
    queryKey: [JOB_LIST_KEY, filters],
    queryFn: () =>
      listJobs({
        limit: DEFAULT_PAGE_SIZE,
        offset: FIRST_PAGE_OFFSET,
        status: filters.status ?? null,
        jobType: filters.jobType ?? null,
      }),
    refetchInterval: (query) => {
      const page: Page<JobRow> | undefined = query.state.data;
      if (page === undefined) return false;
      return page.items.some((job) => !isTerminalJobStatus(job.status))
        ? JOB_POLL_INTERVAL_MS
        : false;
    },
  });

/**
 * Cancel and retry answer with the job's new row, which is written straight
 * into that job's cache entry: the poll would read it a beat later anyway, and
 * the button just pressed should not stay in its old state for that beat. The
 * list is invalidated too, because it shows the same status in a column.
 */
const useJobCommand = (command: (jobId: number) => Promise<JobRow>) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: number) => command(jobId),
    onSuccess: async (job) => {
      queryClient.setQueryData([JOBS_KEY, job.id], job);
      await queryClient.invalidateQueries({ queryKey: [JOB_LIST_KEY] });
    },
  });
};

export const useCancelJobById = () => useJobCommand(cancelJob);

export const useRetryJobById = () => useJobCommand(retryJob);

/** "Clear finished": the record goes, never a job that is still to run. */
export const useClearFinishedJobs = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => clearFinishedJobs(),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: [JOB_LIST_KEY] });
    },
  });
};
