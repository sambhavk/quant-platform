/**
 * The state behind the ML New run form, and the model that form runs against
 * (S-12.5, S-8.6).
 *
 * An ML run names a period rather than a range: the version decided where
 * training, validation and test are, and a run that could name its own dates
 * could read the sealed period by accident. The sizer's parameters are not
 * fields this hook knows - they come from the catalog, so registering a sizer
 * on the backend makes it runnable from this form with no change here (R-18).
 *
 * The model read lives beside the form because the form exists only when a
 * model does: `GET …/model` answering 404 is the screen's "not runnable"
 * state, not an error.
 */
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { HTTP_STATUS_NOT_FOUND } from '@/constants/config';
import { COPY_ML } from '@/constants/copy-ml';
import { DEFAULT_CAPITAL_FRACTION, DEFAULT_STARTING_CAPITAL } from '@/constants/copy-builder';
import { RUN_PERIOD } from '@/constants/copy-runs';
import { ApiError } from '@/services/api-error';
import { DAILY_TIMEFRAME } from '@/services/market-data-service';
import { readTrainedModel } from '@/services/strategy-service';
import { useCatalog } from '@/hooks/use-catalog';
import type {
  BacktestSubmit,
  CatalogEntry,
  ParameterSpec,
  PeriodSet,
  PeriodWindow,
  StrategyVersion,
} from '@/types/domain';

const TRAINED_MODEL_KEY = 'trained-model';
const EMPTY_KEY = '';
const NO_ID = 0;

/**
 * The one parameter whose own registered default cannot be used as offered: a
 * sizer that commits every rupee leaves nothing to pay the first trade's costs
 * with, and the run refuses itself.
 */
const CAPITAL_FRACTION = 'capital_fraction';

export interface PeriodRunFormState {
  period: string;
  startingCapital: number;
  costModelKey: string;
  positionSizerKey: string;
}

export interface PeriodOption {
  key: string;
  label: string;
}

interface DatedWindow {
  startDate: string;
  endDate: string;
}

const startingValueOf = (spec: ParameterSpec): number | string =>
  spec.name === CAPITAL_FRACTION ? DEFAULT_CAPITAL_FRACTION : spec.default;

const parametersOf = (entry: CatalogEntry | undefined): readonly ParameterSpec[] =>
  entry?.parameters ?? [];

const windowOf = (start: string | null | undefined, end: string | null | undefined) =>
  start === null || start === undefined || end === null || end === undefined
    ? null
    : { startDate: start, endDate: end };

const optionFor = (
  periodKey: string,
  dated: DatedWindow,
  planned: PeriodWindow | undefined,
): PeriodOption => ({
  key: periodKey,
  label:
    planned === undefined
      ? COPY_ML.run.periodOptionRange(
          COPY_ML.periodNames[periodKey] ?? periodKey,
          dated.startDate,
          dated.endDate,
        )
      : COPY_ML.run.periodOption(
          COPY_ML.periodNames[periodKey] ?? periodKey,
          dated.startDate,
          dated.endDate,
          planned.session_count,
        ),
});

/**
 * The periods this version can be run over. Training and validation are the
 * version's own stored boundaries; the test period is offered only once the
 * split preview says where it is, because its dates travel with the run
 * rather than with the version (S-25.2 G-4).
 */
const periodOptionsOf = (
  version: StrategyVersion,
  periodSet: PeriodSet | null,
): readonly PeriodOption[] => {
  const training = windowOf(version.training_start, version.training_end);
  const validation = windowOf(version.validation_start, version.validation_end);
  const test =
    periodSet === null ? null : windowOf(periodSet.test.start_date, periodSet.test.end_date);
  return [
    ...(training === null
      ? []
      : [optionFor(RUN_PERIOD.training, training, periodSet?.training)]),
    ...(validation === null
      ? []
      : [optionFor(RUN_PERIOD.validation, validation, periodSet?.validation)]),
    ...(test === null ? [] : [optionFor(RUN_PERIOD.test, test, periodSet?.test)]),
  ];
};

/**
 * The version's model, or the absence of one. A 404 is the answer the Backtest
 * tab is asking for rather than a failure, so it is reported as a state and
 * never retried.
 */
export const useTrainedModel = (strategyId: number, versionId: number | null) => {
  const model = useQuery({
    queryKey: [TRAINED_MODEL_KEY, { strategyId, versionId }],
    enabled: versionId !== null,
    retry: false,
    queryFn: () => readTrainedModel(strategyId, versionId ?? NO_ID),
  });
  const isMissing =
    model.error instanceof ApiError && model.error.status === HTTP_STATUS_NOT_FOUND;
  return {
    ...model,
    isMissing,
    error: isMissing ? null : model.error,
  };
};

export const usePeriodRunForm = (
  version: StrategyVersion | null,
  periodSet: PeriodSet | null,
) => {
  const sizers = useCatalog('position-sizers');
  const benchmarks = useCatalog('benchmark-policies');
  const [state, setState] = useState<PeriodRunFormState>({
    period: EMPTY_KEY,
    startingCapital: DEFAULT_STARTING_CAPITAL,
    costModelKey: EMPTY_KEY,
    positionSizerKey: EMPTY_KEY,
  });
  const [typedParameters, setTypedParameters] = useState<Record<string, number | string>>({});

  const update = <TKey extends keyof PeriodRunFormState>(
    key: TKey,
    value: PeriodRunFormState[TKey],
  ) => {
    setState((current) => ({ ...current, [key]: value }));
  };

  const sizerEntry = (sizers.data?.items ?? []).find(
    (entry) => entry.key === state.positionSizerKey,
  );
  const specs = parametersOf(sizerEntry);

  const valueOf = (spec: ParameterSpec): number | string =>
    typedParameters[spec.name] ?? startingValueOf(spec);

  const setParameter = (spec: ParameterSpec, typed: string) => {
    setTypedParameters((current) => ({
      ...current,
      [spec.name]: spec.allowed_values?.length ? typed : Number(typed),
    }));
  };

  const resetParameter = (spec: ParameterSpec) => {
    setTypedParameters((current) =>
      Object.fromEntries(Object.entries(current).filter(([name]) => name !== spec.name)),
    );
  };

  /**
   * The benchmark is not a field on this form, and its key is still not a
   * literal here: the first registered policy is what a run gets unless a
   * screen offers the choice.
   */
  const benchmarkPolicyKey = benchmarks.data?.items[0]?.key ?? EMPTY_KEY;

  const options = useMemo(
    () => (version === null ? [] : periodOptionsOf(version, periodSet)),
    [version, periodSet],
  );
  const isChosenOffered = options.some((option) => option.key === state.period);
  const isReady =
    version !== null &&
    isChosenOffered &&
    state.costModelKey !== EMPTY_KEY &&
    state.positionSizerKey !== EMPTY_KEY &&
    benchmarkPolicyKey !== EMPTY_KEY;

  const body = useMemo((): BacktestSubmit | null => {
    if (!isReady) return null;
    /**
     * Only the test period carries dates: it is the one period the version
     * does not store, so the window the split preview planned travels with
     * the run that reads it (S-25.2 G-4).
     */
    const test =
      periodSet === null ? null : windowOf(periodSet.test.start_date, periodSet.test.end_date);
    const isTest = state.period === RUN_PERIOD.test;
    return {
      strategy_version_id: version.id,
      starting_capital: state.startingCapital,
      cost_model_key: state.costModelKey,
      seed: version.seed,
      periods: [state.period],
      ...(isTest && test !== null
        ? { start_date: test.startDate, end_date: test.endDate }
        : {}),
      position_sizer_key: state.positionSizerKey,
      position_sizer_parameters: Object.fromEntries(
        specs.map((spec) => [spec.name, { mode: 'manual' as const, value: valueOf(spec) }]),
      ),
      benchmark_policy_key: benchmarkPolicyKey,
      timeframe: DAILY_TIMEFRAME,
    };
    // `valueOf` reads the same two states the dependencies name.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version, isReady, benchmarkPolicyKey, state, specs, typedParameters, periodSet]);

  return {
    state,
    update,
    options,
    sizers,
    specs,
    valueOf,
    setParameter,
    resetParameter,
    isTyped: (spec: ParameterSpec) => spec.name in typedParameters,
    body,
    isReady,
  };
};
