/**
 * The configuration a finished search ran under, read back from the search
 * itself.
 *
 * The backend returns no candidate grid with a search run, so the grid is
 * recovered from the trials: every hyperparameter a trial carries is one axis,
 * and the distinct values across the trials are the values that axis was
 * varied over. That makes the block a report of what ran rather than of what
 * the form happens to hold now, which is the point of showing it beside a past
 * search's trials.
 *
 * The hyperparameter keys are machine keys and no human label for them reaches
 * the dialog, so the key itself is shown with its separators opened out.
 */
import { useMemo } from 'react';
import { formatMachineName } from '@/constants/formats';
import type { SearchRunDetail, TrialRow } from '@/types/domain';

export interface SearchGridAxis {
  name: string;
  label: string;
  valueText: string;
}

export interface SearchConfiguration {
  axes: readonly SearchGridAxis[];
  candidateCount: number;
  repeatCount: number;
  totalFitCount: number;
}

const VALUE_SEPARATOR = ', ';

const ascending = (left: number, right: number): number => left - right;

const axesOf = (trials: readonly TrialRow[]): SearchGridAxis[] => {
  const valuesByName = new Map<string, Set<number>>();
  for (const trial of trials) {
    for (const [name, value] of Object.entries(trial.hyperparameters)) {
      const seen = valuesByName.get(name) ?? new Set<number>();
      seen.add(value);
      valuesByName.set(name, seen);
    }
  }
  return [...valuesByName.entries()].map(([name, values]) => ({
    name,
    label: formatMachineName(name),
    valueText: [...values].sort(ascending).join(VALUE_SEPARATOR),
  }));
};

export const useSearchConfiguration = (
  detail: SearchRunDetail | undefined,
): SearchConfiguration | undefined =>
  useMemo(
    () =>
      detail === undefined
        ? undefined
        : {
            axes: axesOf(detail.trials),
            candidateCount: detail.candidate_count,
            repeatCount: detail.repeat_count,
            totalFitCount: detail.candidate_count * detail.repeat_count,
          },
    [detail],
  );
