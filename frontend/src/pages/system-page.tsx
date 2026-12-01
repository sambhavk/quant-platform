/**
 * System (s-jobs, S-25.2 G-6 and G-8).
 *
 * Three tabs for the two things that are true across every strategy: what the
 * worker is doing, and what is on disk. Storage reports and never repairs on
 * its own - an orphan file is deleted only when a person asks for that one
 * file, and the walk that finds it is a button rather than something the
 * screen does every time it opens.
 */
import { useState, type ReactNode } from 'react';
import { AsyncSection } from '@/components/async-section';
import { ConfirmButton } from '@/components/confirm-button';
import { DataTable, type TableColumn } from '@/components/data-table';
import { ErrorState } from '@/components/error-state';
import { Panel } from '@/components/panel';
import { ScreenHead } from '@/components/screen-head';
import { TabPane } from '@/components/tab-pane';
import { TabStrip, type TabDefinition } from '@/components/tab-strip';
import {
  JOB_STATUS_KEY,
  NO_ITEMS,
  PROGRESS_FRACTION_MAXIMUM,
  PROGRESS_FRACTION_MINIMUM,
} from '@/constants/config';
import { COPY } from '@/constants/copy';
import { COPY_RUNS } from '@/constants/copy-runs';
import { EXTRA_COPY } from '@/constants/copy-system';
import {
  MISSING_VALUE,
  formatBytes,
  formatDigest,
  formatCount,
  formatMoment,
  formatPercent,
  formatRange,
} from '@/constants/formats';
import {
  useArtifactStore,
  useArtifactStoreCheck,
  useDeleteArtifactOrphan,
} from '@/hooks/use-artifact-store';
import { useBarStorage, useDeleteBars } from '@/hooks/use-bar-storage';
import {
  isTerminalJobStatus,
  useCancelJobById,
  useClearFinishedJobs,
  useJobList,
  useRetryJobById,
} from '@/hooks/use-job-status';
import { useRegistryConsistency } from '@/hooks/use-registry-consistency';
import {
  ARTIFACT_STATE_DIGEST_MISMATCH,
  ARTIFACT_STATE_FILE_MISSING,
  ARTIFACT_STATE_MATCHES,
  ARTIFACT_STATE_ORPHAN,
  ARTIFACT_STATE_SUPERSEDED,
  PROBLEM_ARTIFACT_STATES,
} from '@/services/system-service';
import type {
  ArtifactEntry,
  ArtifactStore,
  BarStorage,
  JobRow,
  Page,
  RegistryConsistency,
} from '@/types/domain';

const TAB_JOBS = 'sys-jobs';
const TAB_STORAGE = 'sys-storage';
const TAB_REGISTRY = 'sys-registry';

const ANY_FILTER = '';

const JOB_STATUS_QUEUED = JOB_STATUS_KEY.queued;
const JOB_STATUS_RUNNING = JOB_STATUS_KEY.running;
const JOB_STATUS_SUCCEEDED = JOB_STATUS_KEY.succeeded;
const JOB_STATUS_FAILED = JOB_STATUS_KEY.failed;
const JOB_STATUS_CANCELLED = JOB_STATUS_KEY.cancelled;

const JOB_TYPE_BACKTEST = 'backtest';
const JOB_TYPE_HYPERPARAMETER_SEARCH = 'hyperparameter_search';
const JOB_TYPE_MODEL_FIT = 'model_fit';
const JOB_TYPE_BAR_FETCH = 'bar_fetch';

const CHIP_BASE = 'chip';
const CHIP_OK = 'chip ok';
const CHIP_RUNNING = 'chip run';
const CHIP_BAD = 'chip bad';
const CHIP_WARN = 'chip warn';

const JOB_STATUS_CHIP: Record<string, string> = {
  [JOB_STATUS_QUEUED]: CHIP_BASE,
  [JOB_STATUS_RUNNING]: CHIP_RUNNING,
  [JOB_STATUS_SUCCEEDED]: CHIP_OK,
  [JOB_STATUS_FAILED]: CHIP_BAD,
  [JOB_STATUS_CANCELLED]: CHIP_WARN,
};

const ARTIFACT_STATE_CHIP: Record<string, string> = {
  [ARTIFACT_STATE_MATCHES]: CHIP_OK,
  [ARTIFACT_STATE_SUPERSEDED]: CHIP_BASE,
  [ARTIFACT_STATE_FILE_MISSING]: CHIP_BAD,
  [ARTIFACT_STATE_DIGEST_MISMATCH]: CHIP_BAD,
  [ARTIFACT_STATE_ORPHAN]: CHIP_WARN,
};

const JOB_STATUS_OPTIONS: readonly string[] = [
  JOB_STATUS_QUEUED,
  JOB_STATUS_RUNNING,
  JOB_STATUS_SUCCEEDED,
  JOB_STATUS_FAILED,
  JOB_STATUS_CANCELLED,
];

const JOB_TYPE_OPTIONS: readonly string[] = [
  JOB_TYPE_BACKTEST,
  JOB_TYPE_HYPERPARAMETER_SEARCH,
  JOB_TYPE_MODEL_FIT,
  JOB_TYPE_BAR_FETCH,
];

const JOB_STATUS_LABELS: Record<string, string> = EXTRA_COPY.system.jobStatuses;
const JOB_TYPE_LABELS: Record<string, string> = EXTRA_COPY.system.jobTypes;
const ARTIFACT_STATE_LABELS: Record<string, string> = COPY.system.artifactStates;

const MILLISECONDS_PER_SECOND = 1_000;
const SECONDS_PER_MINUTE = 60;
const MINUTES_PER_HOUR = 60;
const JUST_NOW_SECONDS = 1;
const SINGLE_ITEM = 1;
const NO_STRATEGY_USAGE = 0;

const chipOf = (lookup: Record<string, string>, value: string): string =>
  lookup[value] ?? CHIP_BASE;

const statusChip = (status: string, label: string): ReactNode => (
  <span className={chipOf(JOB_STATUS_CHIP, status)}>
    <i className="dot" />
    {label}
  </span>
);

/**
 * How stale a heartbeat is, rather than when it was sent: a released job is
 * recognised by the gap, not by the clock time.
 */
const heartbeatAge = (sentAt: string | null | undefined): string => {
  if (sentAt === null || sentAt === undefined) return MISSING_VALUE;
  const moment = new Date(sentAt).getTime();
  if (Number.isNaN(moment)) return MISSING_VALUE;
  const seconds = Math.max(0, Math.round((Date.now() - moment) / MILLISECONDS_PER_SECOND));
  if (seconds < JUST_NOW_SECONDS) return EXTRA_COPY.system.heartbeatNow;
  const ago = EXTRA_COPY.system.heartbeatAgo;
  if (seconds < SECONDS_PER_MINUTE) return `${String(seconds)}s ${ago}`;
  const minutes = Math.floor(seconds / SECONDS_PER_MINUTE);
  if (minutes < MINUTES_PER_HOUR) return `${String(minutes)}m ${ago}`;
  return `${String(Math.floor(minutes / MINUTES_PER_HOUR))}h ${ago}`;
};

/**
 * The row's own bar. `JobProgress` is the whole panel one job gets on the Run
 * screen, polling that job on its own; a table of jobs already has every
 * fraction in the page it read, so the cell draws it rather than starting a
 * request per row.
 */
const progressBar = (job: JobRow): ReactNode => (
  <span
    className="prog"
    role="progressbar"
    aria-label={COPY_RUNS.job.progressLabelFor(job.id)}
    aria-valuemin={PROGRESS_FRACTION_MINIMUM}
    aria-valuemax={PROGRESS_FRACTION_MAXIMUM}
    aria-valuenow={job.progress}
    aria-valuetext={formatPercent(job.progress)}
  >
    <i style={{ width: formatPercent(job.progress) }} />
  </span>
);

interface JobActions {
  onRetry: (jobId: number) => void;
  onCancel: (jobId: number) => void;
  isBusy: boolean;
}

const jobColumns = (actions: JobActions): readonly TableColumn<JobRow>[] => [
  {
    header: COPY.system.jobColumns.job,
    align: 'key',
    render: (row) => `#${String(row.id)}`,
  },
  {
    header: EXTRA_COPY.system.jobColumns.type,
    align: 'key',
    render: (row) => row.job_type,
  },
  {
    header: COPY.system.jobColumns.subject,
    render: (row) => row.subject ?? MISSING_VALUE,
  },
  {
    header: COPY.system.jobColumns.status,
    render: (row) => statusChip(row.status, JOB_STATUS_LABELS[row.status] ?? row.status),
  },
  {
    header: COPY.system.jobColumns.progress,
    render: (row) => progressBar(row),
  },
  {
    header: EXTRA_COPY.system.jobColumns.attempt,
    align: 'number',
    render: (row) => formatCount(row.attempt_count),
  },
  {
    header: COPY.system.jobColumns.created,
    align: 'key',
    render: (row) => formatMoment(row.created_at),
  },
  {
    header: COPY.system.jobColumns.heartbeat,
    align: 'key',
    render: (row) => heartbeatAge(row.heartbeat_at),
  },
  {
    header: EXTRA_COPY.system.actionsColumn,
    render: (row) => {
      if (row.status === JOB_STATUS_FAILED) {
        return (
          <button
            type="button"
            className="btn quiet"
            disabled={actions.isBusy}
            onClick={() => {
              actions.onRetry(row.id);
            }}
          >
            {COPY.system.retry}
          </button>
        );
      }
      if (isTerminalJobStatus(row.status) || row.cancel_requested) return null;
      return (
        <button
          type="button"
          className="btn quiet"
          disabled={actions.isBusy}
          onClick={() => {
            actions.onCancel(row.id);
          }}
        >
          {COPY.system.cancel}
        </button>
      );
    },
  },
];

const artifactColumns = (
  onDeleteOrphan: (relativePath: string) => void,
  isBusy: boolean,
): readonly TableColumn<ArtifactEntry>[] => [
  {
    header: COPY.system.artifactColumns.version,
    render: (row) => row.strategy_version_label ?? MISSING_VALUE,
  },
  {
    header: COPY.system.artifactColumns.learner,
    align: 'key',
    render: (row) => row.learner_key ?? MISSING_VALUE,
  },
  {
    header: COPY.system.artifactColumns.path,
    align: 'key',
    render: (row) => row.relative_path,
  },
  {
    header: COPY.system.artifactColumns.bytes,
    align: 'number',
    render: (row) => formatBytes(row.bytes),
  },
  {
    header: COPY.system.artifactColumns.digest,
    align: 'key',
    render: (row) => formatDigest(row.artifact_sha256),
  },
  {
    header: COPY.system.artifactColumns.saved,
    align: 'key',
    render: (row) => formatMoment(row.saved_at),
  },
  {
    header: COPY.system.artifactColumns.state,
    render: (row) => (
      <span className={chipOf(ARTIFACT_STATE_CHIP, row.state)}>
        <i className="dot" />
        {ARTIFACT_STATE_LABELS[row.state] ?? row.state}
      </span>
    ),
  },
  {
    header: EXTRA_COPY.system.actionsColumn,
    render: (row) =>
      row.state === ARTIFACT_STATE_ORPHAN ? (
        <ConfirmButton
          label={COPY.system.deleteOrphan}
          confirmLabel={EXTRA_COPY.system.confirmDelete}
          subject={row.relative_path}
          isDisabled={isBusy}
          onConfirm={() => {
            onDeleteOrphan(row.relative_path);
          }}
        />
      ) : null,
  },
];

const barColumns = (
  onDeleteBars: (symbol: string) => void,
  isBusy: boolean,
): readonly TableColumn<BarStorage>[] => [
  {
    header: COPY.system.barColumns.ticker,
    align: 'key',
    render: (row) => row.symbol,
  },
  {
    header: EXTRA_COPY.system.spanColumn,
    align: 'key',
    render: (row) => formatRange(row.first_date ?? null, row.last_date ?? null),
  },
  {
    header: COPY.system.barColumns.sessions,
    align: 'number',
    render: (row) => formatCount(row.session_count),
  },
  {
    header: COPY.system.barColumns.bytes,
    align: 'number',
    render: (row) => formatBytes(row.estimated_bytes),
  },
  {
    header: COPY.system.barColumns.usedBy,
    align: 'number',
    render: (row) => formatCount(row.used_by_strategy_count),
  },
  {
    header: EXTRA_COPY.system.actionsColumn,
    render: (row) =>
      row.used_by_strategy_count === NO_STRATEGY_USAGE ? (
        <ConfirmButton
          label={COPY.system.deleteBars}
          confirmLabel={EXTRA_COPY.system.confirmDelete}
          subject={row.symbol}
          isDisabled={isBusy}
          onConfirm={() => {
            onDeleteBars(row.symbol);
          }}
        />
      ) : null,
  },
];

const registryColumns: readonly TableColumn<{
  location: string;
  key: string;
}>[] = [
  {
    header: COPY.system.registryColumns.location,
    align: 'key',
    render: (row) => row.location,
  },
  {
    header: COPY.system.registryColumns.key,
    align: 'key',
    render: (row) => row.key,
  },
];

const problemCount = (store: ArtifactStore | undefined): number =>
  store === undefined
    ? NO_ITEMS
    : store.entries.filter((entry) => PROBLEM_ARTIFACT_STATES.includes(entry.state)).length;

const countBadge = (count: number, label: string): string | undefined =>
  count === NO_ITEMS ? undefined : `${String(count)} ${label}`;

const problemBadge = (count: number): string | undefined =>
  countBadge(
    count,
    count === SINGLE_ITEM ? EXTRA_COPY.system.problemLabel : EXTRA_COPY.system.problemsLabel,
  );

/** A badge is omitted rather than passed as undefined, which the strict optional property type forbids. */
const tabOf = (id: string, label: string, badge: string | undefined): TabDefinition => ({
  id,
  label,
  ...(badge === undefined ? {} : { badge }),
});

export const SystemPage = () => {
  const [activeTab, setActiveTab] = useState<string>(TAB_JOBS);
  const [status, setStatus] = useState(ANY_FILTER);
  const [jobType, setJobType] = useState(ANY_FILTER);

  const jobs = useJobList({
    status: status === ANY_FILTER ? undefined : status,
    jobType: jobType === ANY_FILTER ? undefined : jobType,
  });
  const retryJob = useRetryJobById();
  const cancelJob = useCancelJobById();
  const clearFinished = useClearFinishedJobs();

  const artifacts = useArtifactStore();
  const runCheck = useArtifactStoreCheck();
  const deleteOrphan = useDeleteArtifactOrphan();
  const bars = useBarStorage();
  const deleteBarsFor = useDeleteBars();
  const registry = useRegistryConsistency();

  const runningCount =
    jobs.data?.items.filter((job) => job.status === JOB_STATUS_RUNNING).length ?? NO_ITEMS;
  const storageProblems = problemCount(artifacts.data);
  const registryProblems = registry.data?.unregistered_keys.length ?? NO_ITEMS;

  const jobsError = retryJob.error ?? cancelJob.error ?? clearFinished.error;
  const storageError = runCheck.error ?? deleteOrphan.error ?? deleteBarsFor.error;

  return (
    <section className="screen">
      <ScreenHead title={COPY.system.title} lead={EXTRA_COPY.system.lead} />

      <TabStrip
        label={EXTRA_COPY.system.tabsLabel}
        activeId={activeTab}
        onSelect={setActiveTab}
        tabs={[
          tabOf(
            TAB_JOBS,
            COPY.system.jobsTab,
            countBadge(runningCount, EXTRA_COPY.system.runningLabel),
          ),
          tabOf(TAB_STORAGE, COPY.system.storageTab, problemBadge(storageProblems)),
          tabOf(TAB_REGISTRY, COPY.system.registryTab, problemBadge(registryProblems)),
        ]}
      />

      <TabPane tabId={TAB_JOBS} activeId={activeTab}>
        <div className="bar">
          <div className="field">
            <label htmlFor="job-status">{EXTRA_COPY.system.statusFilterLabel}</label>
            <select
              id="job-status"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value);
              }}
            >
              <option value={ANY_FILTER}>{EXTRA_COPY.system.anyOption}</option>
              {JOB_STATUS_OPTIONS.map((one) => (
                <option key={one} value={one}>
                  {JOB_STATUS_LABELS[one] ?? one}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="job-type">{EXTRA_COPY.system.typeFilterLabel}</label>
            <select
              id="job-type"
              value={jobType}
              onChange={(event) => {
                setJobType(event.target.value);
              }}
            >
              <option value={ANY_FILTER}>{EXTRA_COPY.system.anyOption}</option>
              {JOB_TYPE_OPTIONS.map((one) => (
                <option key={one} value={one}>
                  {JOB_TYPE_LABELS[one] ?? one}
                </option>
              ))}
            </select>
          </div>
          <div>
            <button
              type="button"
              className="btn"
              disabled={clearFinished.isPending}
              onClick={() => {
                clearFinished.mutate();
              }}
            >
              {COPY.system.clearFinished}
            </button>
          </div>
        </div>
        <p className="note spaced">{EXTRA_COPY.system.jobsNote}</p>
        {jobsError === null ? null : <ErrorState error={jobsError} />}

        <AsyncSection<Page<JobRow>>
          isPending={jobs.isPending}
          error={jobs.error}
          data={jobs.data}
          isEmpty={(page) => page.items.length === NO_ITEMS}
          emptyMessage={COPY.system.jobsEmpty}
          onRetry={() => void jobs.refetch()}
        >
          {(page) => (
            <Panel title={COPY.system.jobsTab} subtitle={formatCount(page.total)}>
              <DataTable
                columns={jobColumns({
                  onRetry: (jobId) => {
                    retryJob.mutate(jobId);
                  },
                  onCancel: (jobId) => {
                    cancelJob.mutate(jobId);
                  },
                  isBusy: retryJob.isPending || cancelJob.isPending,
                })}
                rows={page.items}
                rowKey={(row) => String(row.id)}
                caption={EXTRA_COPY.system.jobsCaption}
              />
            </Panel>
          )}
        </AsyncSection>
      </TabPane>

      <TabPane tabId={TAB_STORAGE} activeId={activeTab}>
        <p className="note spaced">{EXTRA_COPY.system.storageNote}</p>
        {storageError === null ? null : <ErrorState error={storageError} />}

        <AsyncSection<ArtifactStore>
          isPending={artifacts.isPending}
          error={artifacts.error}
          data={artifacts.data}
          isEmpty={(store) => store.entries.length === NO_ITEMS}
          emptyMessage={EXTRA_COPY.system.artifactsEmpty}
          onRetry={() => void artifacts.refetch()}
        >
          {(store) => (
            <>
              <Panel
                title={COPY.system.artifactsTitle}
                subtitle={`${formatCount(store.file_count)} ${
                  EXTRA_COPY.system.fileCountLabel
                } · ${formatBytes(store.total_bytes)}`}
                actions={
                  <button
                    type="button"
                    className="btn"
                    disabled={runCheck.isPending}
                    onClick={() => {
                      runCheck.mutate();
                    }}
                  >
                    {COPY.system.runCheck}
                  </button>
                }
              >
                <DataTable
                  columns={artifactColumns((relativePath) => {
                    deleteOrphan.mutate(relativePath);
                  }, deleteOrphan.isPending)}
                  rows={store.entries}
                  rowKey={(row) => row.relative_path}
                  caption={EXTRA_COPY.system.artifactsCaption}
                />
              </Panel>
              <p className={store.is_reconciled ? 'note' : 'note sealnote'}>
                {store.is_reconciled ? COPY.system.reconciled : EXTRA_COPY.system.notReconciled}
              </p>
            </>
          )}
        </AsyncSection>

        <AsyncSection<Page<BarStorage>>
          isPending={bars.isPending}
          error={bars.error}
          data={bars.data}
          isEmpty={(page) => page.items.length === NO_ITEMS}
          emptyMessage={EXTRA_COPY.system.barsEmpty}
          onRetry={() => void bars.refetch()}
        >
          {(page) => (
            <Panel
              title={COPY.system.barsTitle}
              subtitle={`${formatCount(page.total)} ${
                EXTRA_COPY.system.tickerCountLabel
              } · ${formatBytes(
                page.items.reduce((total, row) => total + row.estimated_bytes, NO_ITEMS),
              )} ${EXTRA_COPY.system.barsEstimate}`}
            >
              <DataTable
                columns={barColumns((symbol) => {
                  deleteBarsFor.mutate(symbol);
                }, deleteBarsFor.isPending)}
                rows={page.items}
                rowKey={(row) => row.symbol}
                caption={EXTRA_COPY.system.barsCaption}
              />
            </Panel>
          )}
        </AsyncSection>
      </TabPane>

      <TabPane tabId={TAB_REGISTRY} activeId={activeTab}>
        <p className="note spaced">{EXTRA_COPY.system.registryNote}</p>
        <AsyncSection<RegistryConsistency>
          isPending={registry.isPending}
          error={registry.error}
          data={registry.data}
          emptyMessage={COPY.system.registryConsistent}
          onRetry={() => void registry.refetch()}
        >
          {(report) => (
            <Panel title={COPY.system.registryTitle}>
              {report.is_consistent ? (
                <p className="note">{COPY.system.registryConsistent}</p>
              ) : (
                <DataTable
                  columns={registryColumns}
                  rows={report.unregistered_keys}
                  rowKey={(row) => `${row.location}:${row.key}`}
                />
              )}
            </Panel>
          )}
        </AsyncSection>
      </TabPane>
    </section>
  );
};
