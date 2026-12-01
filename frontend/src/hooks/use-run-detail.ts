/**
 * One run: its record, its curve, its fills, and re-running it (S-12.6,
 * S-12.9, S-25.2 G-4 and G-7).
 *
 * The curve and the fills are read only once their tab is open, because a run
 * with ten thousand sessions should not be downloaded to look at its
 * configuration.
 */
import {
  keepPreviousData,
  skipToken,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';
import { DEFAULT_PAGE_SIZE, STRATEGY_KIND } from '@/constants/config';
import { COPY } from '@/constants/copy';
import { RUN_PERIOD } from '@/constants/copy-runs';
import { listRunTrades, readEquityCurve, readRun, submitRun } from '@/services/run-service';
import { JOBS_KEY, JOB_LIST_KEY } from './use-job-status';
import { RUNS_KEY } from './use-runs';
import type { BacktestSubmit, RunDetail } from '@/types/domain';

export const RUN_DETAIL_KEY = 'run';
export const EQUITY_CURVE_KEY = 'run-equity-curve';
export const TRADES_KEY = 'run-trades';

/** A non-numeric `:runId` is a bad link, not a run: it is never requested. */
export const useRunDetail = (runId: number) =>
  useQuery({
    queryKey: [RUN_DETAIL_KEY, runId],
    queryFn: Number.isInteger(runId) ? () => readRun(runId) : skipToken,
  });

export const useRunEquityCurve = (runId: number, isEnabled: boolean) =>
  useQuery({
    queryKey: [EQUITY_CURVE_KEY, runId],
    queryFn: () => readEquityCurve(runId),
    enabled: isEnabled,
  });

export const useRunTrades = (runId: number, offset: number, isEnabled: boolean) =>
  useQuery({
    queryKey: [TRADES_KEY, runId, offset],
    queryFn: () => listRunTrades(runId, { limit: DEFAULT_PAGE_SIZE, offset }),
    enabled: isEnabled,
    /** Paging keeps the fills on screen, so Next and Previous do not vanish. */
    placeholderData: keepPreviousData,
  });

/**
 * Which claim this run's figures support (S-12.9).
 *
 * `training` and `validation` are windows the model was fitted and selected
 * on, so they are in-sample; `test` is the only held-out one. A manual rule
 * set is fitted on nothing, so neither word applies to it and none is
 * printed - a validation figure must never read as out-of-sample, and an
 * unfitted figure must not read as either.
 */
export const sampleLabelFor = (
  period: string,
  strategyKind: string | null | undefined,
): string | null => {
  if (strategyKind !== STRATEGY_KIND.ml) return null;
  if (period === RUN_PERIOD.training || period === RUN_PERIOD.validation) {
    return COPY.run.inSample;
  }
  return period === RUN_PERIOD.test ? COPY.run.outOfSample : null;
};

/**
 * The submit body for re-running a run (S-25.2 G-4).
 *
 * An ML version carries its own training and validation windows, so those are
 * named as periods and no range is sent; the test window belongs to the run
 * rather than to the version, so it is the one period that also sends a range.
 * A manual version has no stored split at all, so it only ever sends a range.
 *
 * The cost model overrides are what the run recorded as its cost model
 * settings, so a run whose fees were overridden re-runs on those same fees
 * rather than on today's defaults. The sizer parameters cannot be sent,
 * because a run keeps only the sizer's key and the round lot its parameters
 * resolved to - not the parameters themselves - so the sizer resolves them
 * again. `reRunHint` says so rather than promising an identical re-run.
 */
export const resubmitBodyOf = (run: RunDetail): BacktestSubmit => {
  const common = {
    strategy_version_id: run.strategy_version_id,
    starting_capital: run.starting_capital,
    cost_model_key: run.cost_model_key,
    cost_model_overrides: run.cost_model_config,
    seed: run.seed,
    position_sizer_key: run.position_sizer_key,
    benchmark_policy_key: run.benchmark_policy_key,
    timeframe: run.timeframe,
  };
  if (run.strategy_kind !== STRATEGY_KIND.ml) {
    return { ...common, start_date: run.start_date, end_date: run.end_date };
  }
  if (run.period === RUN_PERIOD.test) {
    return {
      ...common,
      periods: [run.period],
      start_date: run.start_date,
      end_date: run.end_date,
    };
  }
  return { ...common, periods: [run.period] };
};

/**
 * Re-running writes new rows the Runs list shows and a job two screens show,
 * so the runs list, the single-job entry the progress bar polls and the Jobs
 * screen's page are all invalidated, and the accepted job's id is handed
 * back. The job list is a separate key from the single job, so invalidating
 * one does not reach the other.
 */
export const useResubmitRun = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (run: RunDetail) => submitRun(resubmitBodyOf(run)),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: [RUNS_KEY] });
      await queryClient.invalidateQueries({ queryKey: [JOBS_KEY] });
      await queryClient.invalidateQueries({ queryKey: [JOB_LIST_KEY] });
    },
  });
};
