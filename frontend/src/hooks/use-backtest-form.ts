/**
 * The state behind the New run form on the manual builder (S-12.4, S-8.6).
 *
 * The sizer's parameters are not fields this hook knows: they come from
 * `GET /api/catalog/position-sizers`, so registering a sizer on the backend
 * makes it runnable from this form with no change here (R-18, AC-ext-5).
 *
 * Everything the backend would refuse is refused here first, with a reason:
 * a missing version, an inverted range, cash of zero. A dead Run button that
 * says only "pick a date" is worse than no button at all.
 */
import { useState } from 'react';
import {
  COPY_BUILDER,
  DEFAULT_CAPITAL_FRACTION,
  DEFAULT_STARTING_CAPITAL,
} from '@/constants/copy-builder';
import { DAILY_TIMEFRAME } from '@/services/market-data-service';
import { useCatalog } from '@/hooks/use-catalog';
import { useVersionFetchPlan } from '@/hooks/use-version-fetch-plan';
import type {
  BacktestSubmit,
  CatalogEntry,
  ParameterSpec,
  StrategyVersion,
} from '@/types/domain';

const NO_VERSION = 0;
const NO_CASH = 0;
export const EMPTY_KEY = '';

/**
 * The one parameter whose registered default cannot be offered as it is: a
 * sizer that commits every rupee leaves nothing to pay the first trade's
 * costs with, and the run refuses itself. This mirrors the platform's own
 * `default_capital_fraction` setting, which the API does not serve, so it is a
 * deliberate duplicate and applies to any sizer declaring this parameter.
 */
const CAPITAL_FRACTION = 'capital_fraction';

export interface BacktestFormState {
  versionId: number;
  startDate: string;
  endDate: string;
  startingCapital: number;
  costModelKey: string;
  positionSizerKey: string;
}

const startingValueOf = (spec: ParameterSpec): number | string =>
  spec.name === CAPITAL_FRACTION ? DEFAULT_CAPITAL_FRACTION : spec.default;

const parametersOf = (entry: CatalogEntry | undefined): readonly ParameterSpec[] =>
  entry?.parameters ?? [];

export const useBacktestForm = (
  versions: readonly StrategyVersion[],
  symbol: string | null,
) => {
  const sizers = useCatalog('position-sizers');
  const benchmarks = useCatalog('benchmark-policies');
  const [state, setState] = useState<BacktestFormState>({
    versionId: NO_VERSION,
    startDate: EMPTY_KEY,
    endDate: EMPTY_KEY,
    startingCapital: DEFAULT_STARTING_CAPITAL,
    costModelKey: EMPTY_KEY,
    positionSizerKey: EMPTY_KEY,
  });
  /**
   * Typed values belong to the sizer they were typed for: two sizers may both
   * declare a `window`, and carrying one's value into the other would submit a
   * number the person never chose for it.
   */
  const [typed, setTyped] = useState<{
    sizerKey: string;
    values: Record<string, number | string>;
  }>({ sizerKey: EMPTY_KEY, values: {} });

  const update = <TKey extends keyof BacktestFormState>(
    key: TKey,
    value: BacktestFormState[TKey],
  ) => {
    setState((current) => ({ ...current, [key]: value }));
  };

  const sizerEntry = (sizers.data?.items ?? []).find(
    (entry) => entry.key === state.positionSizerKey,
  );
  const specs = parametersOf(sizerEntry);
  const typedValues = typed.sizerKey === state.positionSizerKey ? typed.values : {};

  const valueOf = (spec: ParameterSpec): number | string =>
    typedValues[spec.name] ?? startingValueOf(spec);

  const setParameter = (spec: ParameterSpec, entered: string) => {
    setTyped({
      sizerKey: state.positionSizerKey,
      values: {
        ...typedValues,
        [spec.name]: spec.allowed_values?.length ? entered : Number(entered),
      },
    });
  };

  const resetParameter = (spec: ParameterSpec) => {
    setTyped({
      sizerKey: state.positionSizerKey,
      values: Object.fromEntries(
        Object.entries(typedValues).filter(([name]) => name !== spec.name),
      ),
    });
  };

  /**
   * The first registered policy is what a run gets, because this form offers
   * no benchmark choice - and the key is still not a literal here.
   */
  const benchmarkPolicyKey = benchmarks.data?.items[0]?.key ?? EMPTY_KEY;
  const version = versions.find((one) => one.id === state.versionId);
  const hasRange = state.startDate !== EMPTY_KEY && state.endDate !== EMPTY_KEY;

  /** What is still missing, in the words the hint prints. */
  const missing: string[] = [];
  if (version === undefined) missing.push(COPY_BUILDER.run.missingVersion);
  if (!hasRange) missing.push(COPY_BUILDER.run.missingRange);
  else if (state.startDate > state.endDate) missing.push(COPY_BUILDER.run.missingOrderedRange);
  if (!(state.startingCapital > NO_CASH)) missing.push(COPY_BUILDER.run.missingCash);
  if (state.costModelKey === EMPTY_KEY) missing.push(COPY_BUILDER.run.missingCostModel);
  if (state.positionSizerKey === EMPTY_KEY) missing.push(COPY_BUILDER.run.missingSizer);
  if (benchmarkPolicyKey === EMPTY_KEY) missing.push(COPY_BUILDER.run.missingBenchmark);
  const isReady = missing.length === NO_CASH;

  const plan = useVersionFetchPlan(
    {
      symbol: symbol ?? EMPTY_KEY,
      startDate: state.startDate,
      endDate: state.endDate,
      strategyVersionId: state.versionId,
    },
    symbol !== null && isReady,
  );

  const body: BacktestSubmit | null =
    version === undefined || !isReady
      ? null
      : {
          strategy_version_id: version.id,
          starting_capital: state.startingCapital,
          cost_model_key: state.costModelKey,
          seed: version.seed,
          start_date: state.startDate,
          end_date: state.endDate,
          position_sizer_key: state.positionSizerKey,
          position_sizer_parameters: Object.fromEntries(
            specs.map((spec) => [spec.name, { mode: 'manual' as const, value: valueOf(spec) }]),
          ),
          benchmark_policy_key: benchmarkPolicyKey,
          timeframe: DAILY_TIMEFRAME,
        };

  return {
    state,
    update,
    sizers,
    benchmarks,
    specs,
    valueOf,
    setParameter,
    resetParameter,
    isTyped: (spec: ParameterSpec) => spec.name in typedValues,
    plan,
    body,
    isReady,
    missing,
  };
};
