/**
 * The candidates a search scored, best first.
 *
 * The hyperparameter columns are the ones the trials actually carry rather
 * than a fixed pair: a family whose search varies three values is tabulated
 * here without a change to this file, which is the same promise the catalog
 * makes everywhere else.
 *
 * A candidate the search has not reached yet has no trial row of its own, so
 * the queued rows are the difference between the trials returned and the
 * candidate count the search declared - a count, not a guess at a result.
 *
 * Every row carries its own repeats beside the mean, on one scale shared by
 * the whole table, because the mean of five repeats is what hides a trial
 * that scored negative on one of them.
 */
import type { ReactNode } from 'react';
import { RepeatSpreadMark, repeatExtentOf } from '@/components/repeat-spread-mark';
import { COPY_ML } from '@/constants/copy-ml';
import { formatMachineName, formatRatio, MISSING_VALUE } from '@/constants/formats';
import { metricLabelOf } from '@/constants/metrics';
import type { TrialRow } from '@/types/domain';

interface TrialTableProps {
  trials: readonly TrialRow[];
  candidateCount: number;
  standardErrorMultiple: number;
  objectiveKey: string;
}

interface TrialView {
  key: string;
  trial: TrialRow | null;
}

const NO_TRIALS = 0;
const QUEUED_KEY_PREFIX = 'queued-';

const hyperparameterNames = (trials: readonly TrialRow[]): readonly string[] => {
  const names: string[] = [];
  for (const trial of trials) {
    for (const name of Object.keys(trial.hyperparameters)) {
      if (!names.includes(name)) names.push(name);
    }
  }
  return names;
};

const queuedViews = (trials: readonly TrialRow[], candidateCount: number): TrialView[] => {
  const queued = Math.max(candidateCount - trials.length, NO_TRIALS);
  return Array.from({ length: queued }, (_unused, offset) => ({
    key: `${QUEUED_KEY_PREFIX}${String(offset)}`,
    trial: null,
  }));
};

/**
 * The one cell that is not a number: what the search has done with this
 * candidate so far. A render function rather than a component of its own,
 * because it is a cell of this table and of nothing else.
 */
const stateChipOf = (trial: TrialRow | null, standardErrorMultiple: number): ReactNode => {
  if (trial === null) return <span className="chip">{COPY_ML.trials.state.queued}</span>;
  if (trial.objective_mean === null) {
    return (
      <span className="chip run">
        <i className="dot" aria-hidden="true" />
        {COPY_ML.trials.state.fitting}
      </span>
    );
  }
  if (trial.is_recommended) {
    return <span className="chip ok">{COPY_ML.trials.state.best}</span>;
  }
  if (trial.is_within_band) {
    return (
      <span className="chip">{COPY_ML.trials.state.withinBand(standardErrorMultiple)}</span>
    );
  }
  return <span className="chip">{COPY_ML.trials.state.scored}</span>;
};

export const TrialTable = ({
  trials,
  candidateCount,
  standardErrorMultiple,
  objectiveKey,
}: TrialTableProps) => {
  const names = hyperparameterNames(trials);
  const repeatExtent = repeatExtentOf(trials.map((trial) => trial.objective_values));
  const rows: readonly TrialView[] = [
    ...trials.map((trial) => ({ key: String(trial.id), trial })),
    ...queuedViews(trials, candidateCount),
  ];

  return (
    <div className="scroll">
      <table>
        <caption>{COPY_ML.trials.caption}</caption>
        <thead>
          <tr>
            <th>{COPY_ML.trials.columns.trial}</th>
            {names.map((name) => (
              <th className="n" key={name}>
                {formatMachineName(name)}
              </th>
            ))}
            <th className="n">{COPY_ML.trials.columns.score(metricLabelOf(objectiveKey))}</th>
            <th className="n">{COPY_ML.trials.columns.standardError}</th>
            <th className="n">{COPY_ML.trials.columns.repeats}</th>
            <th className="n">{COPY_ML.trials.columns.fitSeconds}</th>
            <th>{COPY_ML.trials.columns.state}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              className={row.trial?.is_recommended === true ? 'sel' : undefined}
              key={row.key}
            >
              <td className="n">{row.trial === null ? MISSING_VALUE : String(row.trial.id)}</td>
              {names.map((name) => (
                <td className="n" key={name}>
                  {row.trial === null
                    ? MISSING_VALUE
                    : String(row.trial.hyperparameters[name] ?? MISSING_VALUE)}
                </td>
              ))}
              <td className="n">{formatRatio(row.trial?.objective_mean)}</td>
              <td className="n">{formatRatio(row.trial?.objective_standard_error)}</td>
              <td className="n">
                {row.trial === null || repeatExtent === null ? (
                  MISSING_VALUE
                ) : (
                  <RepeatSpreadMark
                    values={row.trial.objective_values}
                    extent={repeatExtent}
                    formatValue={formatRatio}
                  />
                )}
              </td>
              <td className="n">
                {row.trial === null
                  ? MISSING_VALUE
                  : formatRatio(Number(row.trial.fit_seconds))}
              </td>
              <td>{stateChipOf(row.trial, standardErrorMultiple)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
