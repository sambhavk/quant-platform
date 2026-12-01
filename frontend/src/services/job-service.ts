/**
 * The job endpoints (S-25.2 G-6).
 *
 * One function per endpoint and no logic. A page of jobs names its own
 * subjects, so nothing here looks a subject up per row.
 */
import { JOB_CLEAR_STATUS_TERMINAL } from '@/constants/copy-runs';
import { ENDPOINTS } from '@/constants/endpoints';
import { request } from './api-client';
import type { JobRow, Page } from '@/types/domain';

export interface JobListQuery {
  limit: number;
  offset: number;
  status?: string | null;
  jobType?: string | null;
}

export const listJobs = (query: JobListQuery): Promise<Page<JobRow>> =>
  request<Page<JobRow>>(ENDPOINTS.jobs, {
    query: {
      limit: query.limit,
      offset: query.offset,
      status: query.status,
      job_type: query.jobType,
    },
  });

export const readJob = (jobId: number): Promise<JobRow> =>
  request<JobRow>(ENDPOINTS.jobById(jobId));

export const cancelJob = (jobId: number): Promise<JobRow> =>
  request<JobRow>(ENDPOINTS.jobCancel(jobId), { method: 'POST' });

export const retryJob = (jobId: number): Promise<JobRow> =>
  request<JobRow>(ENDPOINTS.jobRetry(jobId), { method: 'POST' });

/**
 * "Clear finished". The only status the endpoint accepts is `terminal`,
 * because clearing a queued or running job would lose the job rather than the
 * record of one.
 */
export const clearFinishedJobs = async (): Promise<void> => {
  await request<undefined>(ENDPOINTS.jobs, {
    method: 'DELETE',
    query: { status: JOB_CLEAR_STATUS_TERMINAL },
  });
};
