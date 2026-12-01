/**
 * The model-confirmation gate (s-gate, S-12.10, S-25.2).
 *
 * A step inside one ML strategy version, not a place of its own: a search only
 * scores candidates, and this is where one of them becomes the version's
 * model. It is the single irreversible write in the product, so every sentence
 * on it is derived from the search response and nothing is implied that the
 * response does not carry.
 */
import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { CandidateList, type CandidateChoice } from '@/components/candidate-list';
import { ErrorState } from '@/components/error-state';
import { JobProgress } from '@/components/job-progress';
import { ParameterControl } from '@/components/parameter-control';
import { ScreenHead } from '@/components/screen-head';
import {
  CATALOG_LEARNERS,
  FITTED_ON_TRAINING,
  FITTED_ON_TRAINING_AND_VALIDATION,
  MANUAL_CANDIDATE,
  ML_TAB,
  PARAMETER_MODE_MANUAL,
  SELECTION_MODE_MANUAL,
  SELECTION_MODE_RECOMMENDED,
  SELECTION_MODE_WITHIN_BAND,
} from '@/constants/config';
import { COPY_GATE } from '@/constants/copy-gate';
import {
  formatErrorMargin,
  formatParameterMap,
  formatRange,
  formatRatio,
  formatWholePercent,
} from '@/constants/formats';
import { ROUTES, mlBuilderPath } from '@/constants/routes';
import { useCatalog } from '@/hooks/use-catalog';
import { useVersionPeriodSet } from '@/hooks/use-version-period-set';
import { isSearchScoring, useConfirmFit, useSearch } from '@/hooks/use-searches';
import { useStrategy } from '@/hooks/use-strategies';
import type {
  JobAccepted,
  ParameterSpec,
  SearchRunDetail,
  StrategyDetail,
  TrialRow,
} from '@/types/domain';

const DIALOG_HEADING_ID = 'gate-h';
const BAND_LEAD_ID = 'gate-band-lead';
const NO_TRIALS = 0;
const ONE_CANDIDATE = 1;
const LOWEST_SCORE = Number.NEGATIVE_INFINITY;
const NO_SECONDS = 0;
const RATIO_BASE = 1;
const WHY_SEPARATOR = ' ';

type ManualHyperparameters = Record<
  string,
  { mode: typeof PARAMETER_MODE_MANUAL; value: number }
>;

const meanOf = (trial: TrialRow): number => trial.objective_mean ?? LOWEST_SCORE;

const secondsOf = (trial: TrialRow): number => Number(trial.fit_seconds);

const spreadOf = (trial: TrialRow): number => trial.objective_standard_error ?? LOWEST_SCORE;

/** The trials the search says the decision is actually between, best first. */
const candidatesOf = (detail: SearchRunDetail): readonly TrialRow[] =>
  [...detail.trials]
    .filter((trial) => trial.is_within_band && trial.objective_mean !== null)
    .sort((left, right) => meanOf(right) - meanOf(left));

const widestSpreadIdOf = (candidates: readonly TrialRow[]): number | null =>
  candidates.reduce<TrialRow | null>(
    (widest, trial) => (widest === null || spreadOf(trial) > spreadOf(widest) ? trial : widest),
    null,
  )?.id ?? null;

const cheapestSecondsOf = (candidates: readonly TrialRow[]): number =>
  candidates.reduce(
    (cheapest, trial) => Math.min(cheapest, secondsOf(trial)),
    Number.POSITIVE_INFINITY,
  );

/**
 * Why this candidate is on the list, from the response and nothing else: the
 * score, the band, the spread across the repeats, and the cost of fitting it.
 */
const whyOf = (
  trial: TrialRow,
  candidates: readonly TrialRow[],
  detail: SearchRunDetail,
): string => {
  if (trial.id === candidates[0]?.id) {
    return trial.is_recommended ? COPY_GATE.why.recommended : COPY_GATE.why.highest;
  }
  const parts = [COPY_GATE.why.withinBand(detail.standard_error_multiple)];
  const cheapest = cheapestSecondsOf(candidates);
  const seconds = secondsOf(trial);
  if (cheapest > NO_SECONDS && Number.isFinite(seconds) && seconds > cheapest) {
    parts.push(COPY_GATE.why.costsMore(formatWholePercent(seconds / cheapest - RATIO_BASE)));
  }
  if (candidates.length > ONE_CANDIDATE && trial.id === widestSpreadIdOf(candidates)) {
    parts.push(COPY_GATE.why.widestSpread(detail.repeat_count));
  }
  return parts.join(WHY_SEPARATOR);
};

const choicesOf = (
  candidates: readonly TrialRow[],
  detail: SearchRunDetail,
): readonly CandidateChoice[] =>
  candidates.map((trial) => ({
    trialId: trial.id,
    hyperparameters: formatParameterMap(trial.hyperparameters),
    why: whyOf(trial, candidates, detail),
    score: formatRatio(trial.objective_mean),
    standardError: formatErrorMargin(trial.objective_standard_error),
  }));

const selectionModeOf = (selected: number, candidates: readonly TrialRow[]): string => {
  if (selected === MANUAL_CANDIDATE) return SELECTION_MODE_MANUAL;
  const trial = candidates.find((candidate) => candidate.id === selected);
  return trial?.is_recommended === true
    ? SELECTION_MODE_RECOMMENDED
    : SELECTION_MODE_WITHIN_BAND;
};

const defaultSelectionOf = (candidates: readonly TrialRow[]): number => {
  const recommended = candidates.find((trial) => trial.is_recommended);
  return recommended?.id ?? candidates[0]?.id ?? MANUAL_CANDIDATE;
};

const manualHyperparametersOf = (
  specs: readonly ParameterSpec[],
  typed: Readonly<Record<string, string>>,
): ManualHyperparameters | null => {
  const entered: ManualHyperparameters = {};
  for (const spec of specs) {
    const value = Number(typed[spec.name] ?? spec.default);
    if (!Number.isFinite(value)) return null;
    entered[spec.name] = { mode: PARAMETER_MODE_MANUAL, value };
  }
  return entered;
};

interface GateDialogProps {
  strategy: StrategyDetail;
  detail: SearchRunDetail;
}

const GateDialog = ({ strategy, detail }: GateDialogProps) => {
  const [chosen, setChosen] = useState<number | null>(null);
  const [fittedOn, setFittedOn] = useState<string>(FITTED_ON_TRAINING_AND_VALIDATION);
  const [typedValues, setTypedValues] = useState<Record<string, string>>({});
  const [accepted, setAccepted] = useState<JobAccepted | null>(null);
  const learners = useCatalog(CATALOG_LEARNERS);
  const confirmFit = useConfirmFit();

  /**
   * The test window this confirmation will run. It travels with the
   * confirmation because the test period belongs to the run and not to the
   * version, and the fit job has nowhere else to read it from (S-25.2 G-4).
   */
  const periods = useVersionPeriodSet(strategy.symbol, {
    trainingStart: detail.training_start,
    trainingEnd: detail.training_end,
    validationEnd: detail.validation_end,
  });
  const testWindow = periods.testWindow;

  const candidates = useMemo(() => candidatesOf(detail), [detail]);
  const choices = useMemo(() => choicesOf(candidates, detail), [candidates, detail]);
  const selected = chosen ?? defaultSelectionOf(candidates);
  const isManual = selected === MANUAL_CANDIDATE;
  const specs =
    learners.data?.items.find((entry) => entry.key === detail.learner_key)?.parameters ?? [];
  const entered = manualHyperparametersOf(specs, typedValues);
  const isScoring = isSearchScoring(detail);

  const version =
    strategy.versions.find((one) => one.id === detail.strategy_version_id) ?? null;
  const versionLabel =
    version === null
      ? COPY_GATE.versionUnknown
      : COPY_GATE.versionLabel(version.version_number);
  const validationWindow = formatRange(detail.validation_start, detail.validation_end);

  const isConfirmBlocked =
    isScoring ||
    confirmFit.isPending ||
    testWindow === null ||
    (isManual && entered === null) ||
    (!isManual && candidates.length === NO_TRIALS);

  const onConfirm = () => {
    if (testWindow === null) return;
    if (isManual && entered === null) return;
    confirmFit.mutate(
      {
        strategyId: strategy.id,
        versionId: detail.strategy_version_id,
        searchRunId: detail.id,
        ...(isManual ? { hyperparameters: entered ?? {} } : { trialId: selected }),
        fittedOn,
        runTestPeriodAfter: true,
        testStart: testWindow.start_date,
        testEnd: testWindow.end_date,
      },
      {
        onSuccess: (job) => {
          setAccepted(job);
        },
      },
    );
  };

  return (
    <div className="gatewrap">
      <div className="gate" role="dialog" aria-modal="true" aria-labelledby={DIALOG_HEADING_ID}>
        <header>
          <h2 id={DIALOG_HEADING_ID}>{COPY_GATE.dialogTitle(strategy.name, versionLabel)}</h2>
          <p>
            {COPY_GATE.dialogSubtitle(
              detail.id,
              isScoring ? COPY_GATE.stateScoring : COPY_GATE.stateFinished,
              detail.candidate_count,
              detail.objective_key,
            )}
          </p>
        </header>
        <div className="body">
          {detail.abandoned_early ? (
            <p className="note" role="status">
              {COPY_GATE.abandonedEarly}
            </p>
          ) : null}

          <p id={BAND_LEAD_ID}>
            {candidates.length === NO_TRIALS
              ? COPY_GATE.noCandidates
              : COPY_GATE.bandLead(
                  candidates.length,
                  detail.standard_error_multiple,
                  validationWindow,
                )}
          </p>

          <CandidateList
            candidates={choices}
            selected={selected}
            onSelect={setChosen}
            labelledBy={BAND_LEAD_ID}
          />

          {isManual ? (
            specs.length === NO_TRIALS ? (
              <p className="note">{COPY_GATE.manual.specsEmpty}</p>
            ) : (
              <div className="row">
                {specs.map((spec) => (
                  <ParameterControl
                    key={spec.name}
                    spec={spec}
                    value={typedValues[spec.name] ?? spec.default}
                    isModified={typedValues[spec.name] !== undefined}
                    onChange={(value) => {
                      setTypedValues((previous) => ({ ...previous, [spec.name]: value }));
                    }}
                    onReset={() => {
                      setTypedValues((previous) =>
                        Object.fromEntries(
                          Object.entries(previous).filter(([name]) => name !== spec.name),
                        ),
                      );
                    }}
                  />
                ))}
              </div>
            )
          ) : null}

          {isManual && entered === null ? (
            <p className="note" role="alert">
              {COPY_GATE.manual.invalid}
            </p>
          ) : null}

          <div className="row">
            <div className="field">
              <label htmlFor="gate-fitted-on">{COPY_GATE.fittedOn.label}</label>
              <select
                id="gate-fitted-on"
                value={fittedOn}
                onChange={(event) => {
                  setFittedOn(event.target.value);
                }}
              >
                <option value={FITTED_ON_TRAINING_AND_VALIDATION}>
                  {COPY_GATE.fittedOn.trainingAndValidation(
                    formatRange(detail.training_start, detail.validation_end),
                  )}
                </option>
                <option value={FITTED_ON_TRAINING}>
                  {COPY_GATE.fittedOn.trainingOnly(
                    formatRange(detail.training_start, detail.training_end),
                  )}
                </option>
              </select>
            </div>
          </div>

          <div className="row">
            <div className="field date">
              <label htmlFor="gate-last-session">{COPY_GATE.testWindow.lastSessionLabel}</label>
              <input
                id="gate-last-session"
                type="date"
                value={periods.lastSession}
                onChange={(event) => {
                  periods.setLastSession(event.target.value);
                }}
              />
              <span className="hint">{COPY_GATE.testWindow.lastSessionHint}</span>
            </div>
            <p className="hint">
              {testWindow === null
                ? COPY_GATE.testWindow.unresolved
                : COPY_GATE.testWindow.resolved(
                    formatRange(testWindow.start_date, testWindow.end_date),
                    testWindow.session_count,
                  )}
            </p>
          </div>

          {periods.error === null ? null : <ErrorState error={periods.error} />}

          <p className="note sealnote">
            {testWindow === null
              ? COPY_GATE.seal.unknown(versionLabel)
              : COPY_GATE.seal.known(
                  versionLabel,
                  formatRange(testWindow.start_date, testWindow.end_date),
                )}
          </p>

          {isScoring ? (
            <p className="note" role="status">
              {COPY_GATE.scoringHint}
            </p>
          ) : null}

          {confirmFit.error === null ? null : <ErrorState error={confirmFit.error} />}

          {accepted === null ? null : (
            <>
              <p className="note" role="status">
                {COPY_GATE.queued(accepted.job_id)}
              </p>
              <JobProgress jobId={accepted.job_id} />
            </>
          )}
        </div>
        <footer>
          <span className="left">
            {COPY_GATE.recordedAs}{' '}
            <span className="k">
              {COPY_GATE.selectionModeKey(selectionModeOf(selected, candidates))}
            </span>
          </span>
          <Link className="btn" to={mlBuilderPath(strategy.id, ML_TAB.search)}>
            {COPY_GATE.keepSearching}
          </Link>
          <button
            type="button"
            className="btn danger"
            disabled={isConfirmBlocked}
            onClick={onConfirm}
          >
            {confirmFit.isPending ? COPY_GATE.confirming : COPY_GATE.confirm}
          </button>
        </footer>
      </div>
    </div>
  );
};

export const GatePage = () => {
  const params = useParams();
  const strategyId = params.strategyId === undefined ? null : Number(params.strategyId);
  const searchRunId = params.searchRunId === undefined ? null : Number(params.searchRunId);
  const strategy = useStrategy(strategyId);
  const search = useSearch(searchRunId);

  if (strategyId === null || searchRunId === null) {
    return (
      <section className="screen">
        <ErrorState error={new Error(COPY_GATE.missingIds)} />
      </section>
    );
  }

  return (
    <section className="screen">
      <p className="crumb">
        <Link to={ROUTES.strategies}>{COPY_GATE.crumb}</Link>
        {strategy.data === undefined ? null : ` / ${strategy.data.name}`} /{' '}
        {COPY_GATE.searchCrumb(searchRunId)}
      </p>
      <ScreenHead title={COPY_GATE.title} lead={COPY_GATE.lead} />
      <AsyncSection
        isPending={strategy.isPending}
        error={strategy.error}
        data={strategy.data}
        emptyMessage={COPY_GATE.strategyEmpty}
        onRetry={() => void strategy.refetch()}
      >
        {(detail) => (
          <AsyncSection
            isPending={search.isPending}
            error={search.error}
            data={search.data}
            isEmpty={(found) => found.trials.length === NO_TRIALS}
            emptyMessage={COPY_GATE.searchEmpty}
            emptyAction={
              <Link className="btn" to={mlBuilderPath(detail.id, ML_TAB.search)}>
                {COPY_GATE.keepSearching}
              </Link>
            }
            onRetry={() => void search.refetch()}
          >
            {(found) => <GateDialog strategy={detail} detail={found} />}
          </AsyncSection>
        )}
      </AsyncSection>
    </section>
  );
};
