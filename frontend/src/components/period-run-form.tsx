/**
 * The New run form of the ML builder (S-12.5, S-8.6).
 *
 * An ML run names a period rather than a range: the version decided where
 * training, validation and test are, and a run that could name its own dates
 * could read the sealed period by accident. That is what a manual strategy is
 * for, and this form says so rather than offering the fields.
 */
import { CatalogSelect } from './catalog-select';
import { ErrorState } from './error-state';
import { JobProgress } from './job-progress';
import { ParameterControl } from './parameter-control';
import { COPY_ML } from '@/constants/copy-ml';
import type { usePeriodRunForm } from '@/hooks/use-period-run-form';

interface PeriodRunFormProps {
  form: ReturnType<typeof usePeriodRunForm>;
  onSubmit: () => void;
  isSubmitting: boolean;
  submitError: unknown;
  acceptedJobId: number | null;
}

const NO_OPTIONS = 0;
const NO_PERIOD = '';

export const PeriodRunForm = ({
  form,
  onSubmit,
  isSubmitting,
  submitError,
  acceptedJobId,
}: PeriodRunFormProps) => (
  <div className="panel">
    <header>
      <h2>{COPY_ML.run.title}</h2>
      <p>{COPY_ML.run.subtitle}</p>
    </header>
    <div className="body">
      <div className="row">
        <div className="field grow">
          <label htmlFor="ml-run-period">{COPY_ML.run.periodLabel}</label>
          <select
            id="ml-run-period"
            value={form.state.period}
            disabled={form.options.length === NO_OPTIONS}
            onChange={(event) => {
              form.update('period', event.target.value);
            }}
          >
            <option value={NO_PERIOD}>
              {form.options.length === NO_OPTIONS
                ? COPY_ML.run.noPeriods
                : COPY_ML.run.periodLabel}
            </option>
            {form.options.map((option) => (
              <option key={option.key} value={option.key}>
                {option.label}
              </option>
            ))}
          </select>
          <span className="hint">{COPY_ML.run.periodHint}</span>
        </div>
        <div className="field">
          <label htmlFor="ml-run-cash">{COPY_ML.run.cashLabel}</label>
          <input
            id="ml-run-cash"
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
          label={COPY_ML.run.costModelLabel}
        />
        <CatalogSelect
          catalog="position-sizers"
          value={form.state.positionSizerKey}
          onChange={(key) => {
            form.update('positionSizerKey', key);
          }}
          label={COPY_ML.run.sizerLabel}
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

      <div className="row">
        <button
          type="button"
          className="btn primary"
          disabled={!form.isReady || isSubmitting}
          onClick={onSubmit}
        >
          {isSubmitting ? COPY_ML.run.submitting : COPY_ML.run.submit}
        </button>
        <span className="hint">
          {form.isReady ? COPY_ML.run.ready : COPY_ML.run.needsPeriod}
        </span>
      </div>

      {submitError === null || submitError === undefined ? null : (
        <ErrorState error={submitError} />
      )}
      {acceptedJobId === null ? null : (
        <>
          <p className="note" role="status">
            {COPY_ML.run.queued(acceptedJobId)}
          </p>
          <JobProgress jobId={acceptedJobId} />
        </>
      )}
      <p className="hint">{COPY_ML.run.modelNote}</p>
    </div>
  </div>
);
