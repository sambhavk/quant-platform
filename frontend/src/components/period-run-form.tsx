/**
 * The fields of the New run form of the ML builder.
 *
 * An ML run names a period rather than a range: the version decided where
 * training, validation and test are, and a run that could name its own dates
 * could read the sealed period by accident. That is what a manual strategy is
 * for, and this form says so rather than offering the fields.
 *
 * Fields only, and no chrome: the form lives in the New run dialog, which
 * supplies the title, the subtitle and the launch button, the same way the
 * Search tab's dialog carries its candidate grid. A panel header inside a
 * dialog card would be a second frame around one form.
 */
import { CatalogSelect } from './catalog-select';
import { ParameterControl } from './parameter-control';
import { COPY_ML } from '@/constants/copy-ml';
import type { usePeriodRunForm } from '@/hooks/use-period-run-form';

interface PeriodRunFormProps {
  form: ReturnType<typeof usePeriodRunForm>;
}

const NO_OPTIONS = 0;
const NO_PERIOD = '';

export const PeriodRunForm = ({ form }: PeriodRunFormProps) => (
  <div className="stack">
    <div className="row even pair">
      <div className="field">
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
              : COPY_ML.run.periodPlaceholder}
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

    <div className="row even pair">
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
  </div>
);
