/**
 * A queued or running job, re-read until it stops (S-12.6).
 *
 * The bar is determinate because the backend reports a fraction rather than a
 * spinner's worth of nothing, and a search also reports how many trials and
 * fits are done - which is the difference between "it is working" and "it is
 * two thirds of the way through forty trials".
 *
 * A failure shows the `error_code` beside its message: the code is what the
 * person can search for, and Retry is offered only when retrying is what the
 * status allows. A refused Cancel or Retry - a job that finished between the
 * read and the press answers 409 - is printed the same way, because a button
 * that did nothing must say why.
 */
import { JOB_STATUS_KEY } from '@/constants/config';
import { COPY_RUNS } from '@/constants/copy-runs';
import { formatMoment, formatPercent } from '@/constants/formats';
import {
  progressCountersOf,
  useCancelJobById,
  useJobStatus,
  useRetryJobById,
} from '@/hooks/use-job-status';
import { AsyncSection } from './async-section';
import { ErrorState } from './error-state';
import type { JobRow } from '@/types/domain';

const PROGRESS_MINIMUM = 0;
const PROGRESS_MAXIMUM = 1;

const isCancellable = (job: JobRow): boolean =>
  !job.cancel_requested &&
  (job.status === JOB_STATUS_KEY.queued || job.status === JOB_STATUS_KEY.running);

interface JobProgressProps {
  jobId: number;
}

export const JobProgress = ({ jobId }: JobProgressProps) => {
  const job = useJobStatus(jobId);
  const cancel = useCancelJobById();
  const retry = useRetryJobById();

  return (
    <AsyncSection
      isPending={job.isPending}
      error={job.error}
      data={job.data}
      emptyMessage={COPY_RUNS.job.missing}
      onRetry={() => void job.refetch()}
    >
      {(row) => {
        const counters = progressCountersOf(row);
        return (
          <div className="panel">
            <header>
              <h2>{`${COPY_RUNS.job.title} ${String(row.id)} · ${row.job_type}`}</h2>
              <p>
                {`${row.subject ?? ''} ${COPY_RUNS.job.attemptLabel(row.attempt_count)}`.trim()}
              </p>
            </header>
            <div className="body stack">
              <div
                className="prog"
                role="progressbar"
                aria-label={COPY_RUNS.job.progressLabel}
                aria-valuemin={PROGRESS_MINIMUM}
                aria-valuemax={PROGRESS_MAXIMUM}
                aria-valuenow={row.progress}
                aria-valuetext={formatPercent(row.progress)}
              >
                <i style={{ width: formatPercent(row.progress) }} />
              </div>
              <p className="hint">
                {[
                  row.status,
                  formatPercent(row.progress),
                  counters?.trials === undefined || counters.trials === null
                    ? null
                    : COPY_RUNS.job.trialsLabel(counters.trials.done, counters.trials.total),
                  counters?.fits === undefined || counters.fits === null
                    ? null
                    : COPY_RUNS.job.fitsLabel(counters.fits.done, counters.fits.total),
                  row.heartbeat_at === null || row.heartbeat_at === undefined
                    ? null
                    : `${COPY_RUNS.job.heartbeatLabel} ${formatMoment(row.heartbeat_at)}`,
                  row.cancel_requested ? COPY_RUNS.job.cancelRequested : null,
                ]
                  .filter((part): part is string => part !== null)
                  .join(' · ')}
              </p>
              {row.error_code === null || row.error_code === undefined ? null : (
                <p className="note" role="alert">
                  <span className="k">{row.error_code}</span>
                  {` ${row.error_message ?? ''}`}
                </p>
              )}
              {cancel.error === null ? null : <ErrorState error={cancel.error} />}
              {retry.error === null ? null : <ErrorState error={retry.error} />}
              <div className="acts">
                {isCancellable(row) ? (
                  <button
                    type="button"
                    className="btn danger"
                    disabled={cancel.isPending}
                    onClick={() => {
                      cancel.mutate(jobId);
                    }}
                  >
                    {cancel.isPending ? COPY_RUNS.job.cancelling : COPY_RUNS.job.cancel}
                  </button>
                ) : null}
                {row.status === JOB_STATUS_KEY.failed ? (
                  <button
                    type="button"
                    className="btn"
                    disabled={retry.isPending}
                    onClick={() => {
                      retry.mutate(jobId);
                    }}
                  >
                    {retry.isPending ? COPY_RUNS.job.retrying : COPY_RUNS.job.retry}
                  </button>
                ) : null}
              </div>
            </div>
          </div>
        );
      }}
    </AsyncSection>
  );
};
