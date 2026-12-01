/**
 * The Backtest tab of the manual builder (S-12.4).
 *
 * The form offers saved versions only, and the table below it is every run of
 * this strategy: the range is part of a run, not of the strategy, so the same
 * rules over two windows are two rows and not one.
 */
import { Link } from 'react-router-dom';
import { AsyncSection } from './async-section';
import { BacktestForm } from './backtest-form';
import { DataTable } from './data-table';
import { NO_ITEMS } from '@/constants/config';
import { RUN_COLUMNS } from '@/constants/run-columns';
import { COPY_BUILDER } from '@/constants/copy-builder';
import { ROUTES } from '@/constants/routes';
import type { useBacktestForm } from '@/hooks/use-backtest-form';
import type { Page, RunSummary, StrategyVersion } from '@/types/domain';
import type { UseQueryResult } from '@tanstack/react-query';

interface ManualBacktestTabProps {
  form: ReturnType<typeof useBacktestForm>;
  versions: readonly StrategyVersion[];
  runs: UseQueryResult<Page<RunSummary>>;
  isSubmitting: boolean;
  submitError: unknown;
  acceptedJobId: number | null;
  onSubmit: () => void;
}

export const ManualBacktestTab = ({
  form,
  versions,
  runs,
  isSubmitting,
  submitError,
  acceptedJobId,
  onSubmit,
}: ManualBacktestTabProps) => (
  <>
    <BacktestForm
      form={form}
      versions={versions}
      isSubmitting={isSubmitting}
      submitError={submitError}
      acceptedJobId={acceptedJobId}
      onSubmit={onSubmit}
    />

    <div className="panel">
      <header>
        <h2>{COPY_BUILDER.run.runsTitle}</h2>
        <p>{COPY_BUILDER.run.runsSubtitle}</p>
      </header>
      <AsyncSection
        isPending={runs.isPending}
        error={runs.error}
        data={runs.data}
        isEmpty={(page) => page.items.length === NO_ITEMS}
        emptyMessage={COPY_BUILDER.run.runsEmpty}
        onRetry={() => void runs.refetch()}
      >
        {(page) => (
          <DataTable
            columns={RUN_COLUMNS}
            rows={page.items}
            rowKey={(row) => String(row.id)}
            caption={COPY_BUILDER.run.runsSubtitle}
          />
        )}
      </AsyncSection>
    </div>

    <div className="row">
      <Link className="btn" to={ROUTES.compare}>
        {COPY_BUILDER.run.compare}
      </Link>
    </div>
  </>
);
