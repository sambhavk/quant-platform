/**
 * The New run form both builders show (S-12.4, S-8.6).
 *
 * It offers saved versions only: the draft is not in the list until it is
 * saved, which is the screen's own promise that a result can always be traced
 * to rules that have not changed since. The sizer's own parameters are
 * rendered from the catalog, so a sizer registered on the backend is runnable
 * here without a change to this file (R-18).
 */
import { AsyncSection } from './async-section';
import { CatalogSelect } from './catalog-select';
import { ErrorState } from './error-state';
import { JobProgress } from './job-progress';
import { ParameterControl } from './parameter-control';
import { COPY_BUILDER } from '@/constants/copy-builder';
import { formatCount } from '@/constants/formats';
import type { useBacktestForm } from '@/hooks/use-backtest-form';
import type { StrategyVersion } from '@/types/domain';

interface BacktestFormProps {
  form: ReturnType<typeof useBacktestForm>;
  versions: readonly StrategyVersion[];
  onSubmit: () => void;
  isSubmitting: boolean;
  submitError: unknown;
  acceptedJobId: number | null;
}

const NO_VERSION = 0;
const PLAN_SKELETON_ROWS = 1;
const READY_HINT_ID = 'run-ready-hint';

export const BacktestForm = ({
  form,
  versions,
  onSubmit,
  isSubmitting,
  submitError,
  acceptedJobId,
}: BacktestFormProps) => {
  const plan = form.plan.data;

  return (
    <div className="panel">
      <header>
        <h2>{COPY_BUILDER.run.title}</h2>
        <p>{COPY_BUILDER.run.subtitle}</p>
      </header>
      <div className="body">
        <div className="row">
          <div className="field grow">
            <label htmlFor="run-version">{COPY_BUILDER.run.versionLabel}</label>
            <select
              id="run-version"
              value={String(form.state.versionId)}
              disabled={versions.length === 0}
              aria-describedby={READY_HINT_ID}
              onChange={(event) => {
                form.update('versionId', Number(event.target.value));
              }}
            >
              <option value={String(NO_VERSION)}>
                {versions.length === 0
                  ? COPY_BUILDER.run.noVersions
                  : COPY_BUILDER.run.versionLabel}
              </option>
              {versions.map((version) => (
                <option key={version.id} value={String(version.id)}>
                  v{String(version.version_number)}
                </option>
              ))}
            </select>
            <span className="hint">{COPY_BUILDER.run.versionHint}</span>
          </div>
          <div className="field">
            <label htmlFor="run-from">{COPY_BUILDER.run.fromLabel}</label>
            <input
              id="run-from"
              type="date"
              value={form.state.startDate}
              onChange={(event) => {
                form.update('startDate', event.target.value);
              }}
            />
          </div>
          <div className="field">
            <label htmlFor="run-to">{COPY_BUILDER.run.toLabel}</label>
            <input
              id="run-to"
              type="date"
              value={form.state.endDate}
              onChange={(event) => {
                form.update('endDate', event.target.value);
              }}
            />
          </div>
          <div className="field">
            <label htmlFor="run-cash">{COPY_BUILDER.run.cashLabel}</label>
            <input
              id="run-cash"
              type="number"
              value={String(form.state.startingCapital)}
              onChange={(event) => {
                form.update('startingCapital', Number(event.target.value));
              }}
            />
          </div>
        </div>

        <div className="row">
          <CatalogSelect
            catalog="cost-models"
            value={form.state.costModelKey}
            onChange={(key) => {
              form.update('costModelKey', key);
            }}
            label={COPY_BUILDER.run.costModelLabel}
          />
          <CatalogSelect
            catalog="position-sizers"
            value={form.state.positionSizerKey}
            onChange={(key) => {
              form.update('positionSizerKey', key);
            }}
            label={COPY_BUILDER.run.sizerLabel}
          />
          {form.specs.map((spec) => (
            <ParameterControl
              key={spec.name}
              spec={spec}
              value={form.valueOf(spec)}
              isModified={form.isTyped(spec)}
              onChange={(typed) => {
                form.setParameter(spec, typed);
              }}
              onReset={() => {
                form.resetParameter(spec);
              }}
            />
          ))}
        </div>

        {form.benchmarks.error === null ? null : (
          <ErrorState
            error={form.benchmarks.error}
            onRetry={() => void form.benchmarks.refetch()}
          />
        )}

        <div className="row">
          <button
            type="button"
            className="btn primary"
            disabled={!form.isReady || isSubmitting}
            onClick={onSubmit}
          >
            {isSubmitting ? COPY_BUILDER.run.submitting : COPY_BUILDER.run.submit}
          </button>
          <span className="hint" id={READY_HINT_ID}>
            {form.isReady ? COPY_BUILDER.run.readyHint : COPY_BUILDER.run.needs(form.missing)}
          </span>
        </div>

        {submitError === null || submitError === undefined ? null : (
          <ErrorState error={submitError} />
        )}
        {acceptedJobId === null ? null : (
          <>
            <p className="note" role="status">
              {COPY_BUILDER.run.queued(acceptedJobId)}
            </p>
            <JobProgress jobId={acceptedJobId} />
          </>
        )}
        {form.isReady ? (
          <AsyncSection
            isPending={form.plan.isPending}
            error={form.plan.error}
            data={plan}
            emptyMessage={COPY_BUILDER.run.planUnknown}
            onRetry={() => void form.plan.refetch()}
            skeletonRows={PLAN_SKELETON_ROWS}
          >
            {(ready) => (
              <p className="note">
                {formatCount(ready.session_count)} {COPY_BUILDER.run.planPrefix}{' '}
                {ready.is_fetch_required
                  ? COPY_BUILDER.run.planMissing(ready.missing_count, ready.fetch_start)
                  : COPY_BUILDER.run.planHeld}
              </p>
            )}
          </AsyncSection>
        ) : null}
      </div>
    </div>
  );
};
