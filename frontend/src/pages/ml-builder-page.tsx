/**
 * ML model strategy builder.
 *
 * The whole screen turns on one rule: a version is only runnable once a model
 * has been confirmed for it, because confirming is what picks the model and
 * unseals the test period. So the Backtest tab offers a run form when the
 * version has a model and explains the three missing steps when it does not,
 * and nothing on the other four tabs is fitted - they describe a configuration
 * a search will be asked to score.
 */
import { Fragment, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { CandidateGridEditor } from '@/components/candidate-grid-editor';
import { CatalogSelect } from '@/components/catalog-select';
import { CompareRunsLink } from '@/components/compare-runs-link';
import { DataTable, type TableColumn } from '@/components/data-table';
import { DatasetCoverageNote } from '@/components/dataset-coverage-note';
import { ErrorState } from '@/components/error-state';
import { IndicatorSelectionPanel } from '@/components/indicator-selection-panel';
import { JobProgress } from '@/components/job-progress';
import { LabelThresholdReadout } from '@/components/label-threshold-readout';
import { ModalDialog } from '@/components/modal-dialog';
import { ModelInUsePanel } from '@/components/model-in-use-panel';
import { ParameterControl } from '@/components/parameter-control';
import { PeriodRibbon } from '@/components/period-ribbon';
import { PeriodRunForm } from '@/components/period-run-form';
import { SavedPeriodsPanel } from '@/components/saved-periods-panel';
import { ScreenHead } from '@/components/screen-head';
import { SearchHistoryTable } from '@/components/search-history-table';
import { SearchMethodSelect } from '@/components/search-method-select';
import { StrategyBasicsPanel } from '@/components/strategy-basics-panel';
import { StrategyFlow, type FlowStep } from '@/components/strategy-flow';
import { TabPane } from '@/components/tab-pane';
import { TabStrip } from '@/components/tab-strip';
import { TrialsDialog } from '@/components/trials-dialog';
import { COPY } from '@/constants/copy';
import { COPY_BUILDER } from '@/constants/copy-builder';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import { COPY_ML } from '@/constants/copy-ml';
import {
  LABEL_PARAMETER_NAME,
  LEARNER_EXTRA_REQUIRES_DISCRETIZATION,
  ML_TAB,
  ML_TABS,
  ML_TAB_PARAM,
  NO_ITEMS,
  QUANTILE_PARAMETER_NAMES,
  SPLIT_KEYS,
  STRATEGY_KIND,
} from '@/constants/config';
import { DEFAULT_RUN_ORDER_KEY, METRIC_KEY } from '@/constants/copy-runs';
import { periodBoundMessagesOf } from '@/constants/period-bound-error';
import {
  formatCount,
  formatMoment,
  formatRange,
  formatRatio,
  formatSignedPercent,
} from '@/constants/formats';
import { ROUTES, gatePath, mlBuilderPath, runPath } from '@/constants/routes';
import { useCancelJobById } from '@/hooks/use-job-status';
import { useLabelThresholdPreview } from '@/hooks/use-label-threshold-preview';
import { useCatalog } from '@/hooks/use-catalog';
import { useIndicators } from '@/hooks/use-indicators';
import { useCandidateGrid } from '@/hooks/use-candidate-grid';
import {
  emptyMlDraft,
  isCustomSplit,
  isMlDraftEdited,
  mlConfigOf,
  mlDraftFromVersion,
  mlConfigDefaultsOf,
  mlLearnerKeyOf,
  useMlDraft,
  type MlConfigDefaults,
} from '@/hooks/use-ml-draft';
import { useRangeCoverage } from '@/hooks/use-range-coverage';
import { isPeriodSetReady, usePeriodSet } from '@/hooks/use-period-set';
import { useVersionPeriodSet } from '@/hooks/use-version-period-set';
import { usePeriodRunForm, useTrainedModel } from '@/hooks/use-period-run-form';
import { useSearchMethods } from '@/hooks/use-search-methods';
import { useRuns } from '@/hooks/use-runs';
import { useAddStrategyVersion, useCreateStrategy, useStrategy } from '@/hooks/use-strategies';
import {
  isSearchScoring,
  useSearch,
  useSearchJob,
  useStartSearch,
  useVersionSearches,
} from '@/hooks/use-searches';
import { useSubmitRun } from '@/hooks/use-submit-run';
import { useSymbols } from '@/hooks/use-symbols';
import type {
  PeriodSet,
  RunSummary,
  SearchRunDetail,
  StrategyDetail,
  StrategyVersion,
  TrainedModel,
} from '@/types/domain';
import type { IndicatorSelection } from '@/types/strategy-config';

const FIRST_VERSION = 1;
const NEXT = 1;
const SCORED_NONE = 0;
const SINGLE_FIT_PER_CANDIDATE = 1;
const PERCENT_SCALE = 100;
const PLAN_SKELETON_ROWS = 1;
const WHOLE_PERCENT = 0;
/** A date input that has not been filled in, which bounds nothing. */
const NO_SESSION = '';

const runColumns: readonly TableColumn<RunSummary>[] = [
  {
    header: COPY_ML.runs.columns.run,
    render: (row) => <Link to={runPath(row.id)}>{String(row.id)}</Link>,
  },
  {
    header: COPY_ML.runs.columns.version,
    align: 'key',
    render: (row) =>
      row.version_number === null || row.version_number === undefined
        ? '—'
        : `v${String(row.version_number)}`,
  },
  { header: COPY_ML.runs.columns.period, align: 'key', render: (row) => row.period },
  {
    header: COPY_ML.runs.columns.return,
    align: 'number',
    render: (row) => formatSignedPercent(row.metrics[METRIC_KEY.cumulativeReturn]),
  },
  {
    header: COPY_ML.runs.columns.sharpe,
    align: 'number',
    render: (row) => formatRatio(row.metrics[METRIC_KEY.sharpeRatio]),
  },
  {
    header: COPY_ML.runs.columns.finished,
    align: 'key',
    render: (row) => formatMoment(row.created_at),
  },
];

const scoredCount = (detail: SearchRunDetail): number =>
  detail.trials.filter((trial) => trial.objective_mean !== null).length;

/**
 * How far along the bar is drawn. A search that declared no candidates reads
 * as empty rather than as a division by zero.
 */
const scoredWidth = (detail: SearchRunDetail): string => {
  if (detail.candidate_count === SCORED_NONE) return `${String(SCORED_NONE)}%`;
  const share = (scoredCount(detail) / detail.candidate_count) * PERCENT_SCALE;
  return `${share.toFixed(WHOLE_PERCENT)}%`;
};

const flowStepsOf = (
  current: StrategyVersion | null,
  search: SearchRunDetail | undefined,
  model: TrainedModel | undefined,
): readonly FlowStep[] => [
  current === null
    ? {
        state: 'blocked',
        title: COPY_ML.flow.nothingSavedTitle,
        detail: COPY_ML.flow.nothingSavedDetail,
      }
    : {
        state: 'done',
        title: COPY_ML.flow.savedTitle(current.version_number),
        detail: formatMoment(current.created_at),
      },
  search === undefined
    ? {
        state: 'blocked',
        title: COPY_ML.flow.noSearchTitle,
        detail: COPY_ML.flow.noSearchDetail,
      }
    : {
        state: isSearchScoring(search) ? 'ready' : 'done',
        title: COPY_ML.flow.searchTitle(search.id),
        detail: isSearchScoring(search)
          ? COPY_ML.flow.searchRunningDetail
          : COPY_ML.flow.searchDetail(scoredCount(search)),
      },
  model === undefined
    ? {
        state: 'blocked',
        title: COPY_ML.flow.noModelTitle,
        detail: COPY_ML.flow.noModelDetail,
      }
    : {
        state: 'done',
        title: COPY_ML.flow.modelTitle,
        detail: COPY_ML.flow.modelDetail(model.learner_key),
      },
  model === undefined
    ? {
        state: 'blocked',
        title: COPY_ML.flow.notRunnableTitle,
        detail: COPY_ML.flow.notRunnableDetail,
      }
    : {
        state: 'ready',
        title: COPY_ML.flow.runnableTitle,
        detail: COPY_ML.flow.runnableDetail,
      },
];

const lockedFlowStepsOf = (current: StrategyVersion | null): readonly FlowStep[] => [
  current === null
    ? {
        state: 'blocked',
        title: COPY_ML.flow.nothingSavedTitle,
        detail: COPY_ML.flow.nothingSavedDetail,
      }
    : {
        state: 'done',
        title: COPY_ML.flow.savedTitle(current.version_number),
        detail: formatMoment(current.created_at),
      },
  {
    state: 'blocked',
    title: COPY_ML.flow.noSearchTitle,
    detail: COPY_ML.flow.noSearchDetail,
  },
  {
    state: 'blocked',
    title: COPY_ML.flow.noModelTitle,
    detail: COPY_ML.flow.noModelDetail,
  },
  {
    state: 'blocked',
    title: COPY_ML.flow.notRunnableTitle,
    detail: COPY_ML.flow.notRunnableDetail,
  },
];

interface PeriodCutFieldProps {
  fieldId: string;
  label: string;
  value: string;
  /**
   * The range's own edges, as the person typed them above: the native picker
   * then refuses a boundary outside the window before the server has to.
   */
  firstSession: string;
  lastSession: string;
  /** What the server refused this boundary for, when it refused this one. */
  error: string | undefined;
  onChange: (date: string) => void;
}

/**
 * One boundary of a custom split, with the refusal that names it.
 *
 * The two cuts are the same control twice, and the one thing that differs is
 * which of them the server refused, so the field error is wired here once
 * rather than repeated per boundary.
 */
const PeriodCutField = ({
  fieldId,
  label,
  value,
  firstSession,
  lastSession,
  error,
  onChange,
}: PeriodCutFieldProps) => {
  const errorId = `${fieldId}-error`;
  return (
    <div className="field">
      <label htmlFor={fieldId}>{label}</label>
      <input
        id={fieldId}
        type="date"
        value={value}
        {...(firstSession === NO_SESSION ? {} : { min: firstSession })}
        {...(lastSession === NO_SESSION ? {} : { max: lastSession })}
        aria-invalid={error !== undefined}
        {...(error === undefined ? {} : { 'aria-describedby': errorId })}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
      {error === undefined ? null : (
        <span className="hint chip bad" id={errorId} role="alert">
          {error}
        </span>
      )}
    </div>
  );
};

/**
 * The builder, which is only mounted once the ML kind's config defaults have
 * been served: a draft field has no honest starting value before then, and the
 * page withholds the form rather than opening it on a placeholder.
 */
const MlBuilder = ({
  strategy,
  configDefaults,
}: {
  strategy: StrategyDetail;
  configDefaults: MlConfigDefaults;
}) => {
  const [params] = useSearchParams();
  const requestedTab = params.get(ML_TAB_PARAM);
  /**
   * The tab a link asked for, checked against the tabs that exist: a stale or
   * hand-typed one opens the first tab rather than an empty tabset.
   */
  const [activeTab, setActiveTab] = useState<string>(
    ML_TABS.find((tab) => tab === requestedTab) ?? ML_TAB.periods,
  );
  const [loadedVersionId, setLoadedVersionId] = useState<number | null>(null);
  const [acceptedJobId, setAcceptedJobId] = useState<number | null>(null);
  const [searchJobId, setSearchJobId] = useState<number | null>(null);
  const [pickedSearchId, setPickedSearchId] = useState<number | null>(null);
  const [isConfiguringSearch, setIsConfiguringSearch] = useState(false);
  const [isConfiguringRun, setIsConfiguringRun] = useState(false);
  const [searchKey, setSearchKey] = useState('');
  const [objectiveKey, setObjectiveKey] = useState('');
  const {
    draft,
    update,
    resetTo,
    setLearnerParameter,
    setLabelParameter,
    clearLearnerParameter,
    clearLabelParameter,
  } = useMlDraft(configDefaults);

  const current = strategy.current_version ?? null;
  const indicators = useIndicators();
  const learners = useCatalog('learners');
  const labelBuilders = useCatalog('label-builders');
  const searches = useVersionSearches(current?.id ?? null);
  const newestSearchId = searches.data?.items[0]?.id ?? null;
  /**
   * The newest search is what the flow at the top of the screen describes -
   * where this version has got to - while the one selected in the history is
   * what the trials below show. They are the same query when nothing has been
   * selected, which is the ordinary case.
   */
  const newestSearch = useSearch(newestSearchId);
  const search = useSearch(pickedSearchId);
  const model = useTrainedModel(strategy.id, current?.id ?? null);
  const addVersion = useAddStrategyVersion();
  const startSearch = useStartSearch();
  /**
   * The job the search was queued as. Watching it is what refreshes the list
   * the moment the search finishes, without a reload.
   */
  useSearchJob(searchJobId);
  const cancelJob = useCancelJobById();
  const submitRun = useSubmitRun();
  const runs = useRuns({
    strategyId: strategy.id,
    period: null,
    orderBy: DEFAULT_RUN_ORDER_KEY,
  });

  const span = {
    symbol: strategy.symbol ?? null,
    firstSession: draft.firstSession,
    lastSession: draft.lastSession,
    splitKey: draft.splitKey,
    trainingEnd: draft.trainingEnd,
    validationEnd: draft.validationEnd,
  };
  /**
   * The saved version's family, which is what the Search tab offers methods
   * for: a search request names one of that family's `search_key`s, and the
   * family a version stores is not always the one the draft now holds.
   */
  const searchLearnerKey = current === null ? draft.learnerKey : mlLearnerKeyOf(current);
  const searchMethods = useSearchMethods(searchLearnerKey);
  const draftRange = {
    symbol: span.symbol,
    startDate: span.firstSession,
    endDate: span.lastSession,
  };
  const periodSet = usePeriodSet(span);
  const periodCoverage = useRangeCoverage(draftRange);
  const planned: PeriodSet | null = periodSet.data ?? null;
  /**
   * A refused boundary, marked at the input that holds it. The error card stays
   * as well: it carries the code, and this says which date to change.
   */
  const boundMessages = periodBoundMessagesOf(periodSet.error);
  /**
   * The saved version's own three periods, which is what the Backtest tab runs
   * over. Not the preview above: that one is planned from the span being typed
   * on the Periods tab, so a version opened for a backtest - nothing typed -
   * would be offered training and validation and no test period at all, which
   * is the one period a confirmed model exists to be measured on.
   */
  const versionPeriods = useVersionPeriodSet(
    strategy.symbol,
    current === null
      ? null
      : {
          trainingStart: current.training_start,
          trainingEnd: current.training_end,
          validationEnd: current.validation_end,
        },
  );
  const form = usePeriodRunForm(current, versionPeriods.planned);

  useEffect(() => {
    if (current !== null && current.id !== loadedVersionId) {
      resetTo(mlDraftFromVersion(current, configDefaults));
      setLoadedVersionId(current.id);
      // A search belongs to one version, so a selection made against the last
      // one would point the trials at a measurement of a different claim.
      setPickedSearchId(null);
    }
  }, [current, configDefaults, loadedVersionId, resetTo]);

  const learnerEntry = (learners.data?.items ?? []).find(
    (entry) => entry.key === draft.learnerKey,
  );
  /**
   * The family the grid is labelled from, which is the saved version's rather
   * than the draft's: the candidate values belong to the method being run, and
   * a draft edited to another family would label them from specs the method
   * does not search.
   */
  const searchLearnerEntry = (learners.data?.items ?? []).find(
    (entry) => entry.key === searchLearnerKey,
  );
  const labelEntry = (labelBuilders.data?.items ?? []).find(
    (entry) => entry.key === draft.labelBuilderKey,
  );
  /**
   * What the two quantiles resolve to over the training period, for the values
   * currently in the draft. The window is the planned one when the Periods tab
   * has produced it and the saved version's otherwise, so editing the split
   * moves the bars with it. `null` until a version is saved: the preview reads
   * stored bars, and nothing here may cause them to be fetched.
   */
  const labelPreviewQuery =
    current === null
      ? null
      : {
          strategyId: strategy.id,
          versionId: current.id,
          forwardDays: draft.labelParameters[LABEL_PARAMETER_NAME.forwardDays],
          buyQuantile: draft.labelParameters[LABEL_PARAMETER_NAME.buyQuantile],
          sellQuantile: draft.labelParameters[LABEL_PARAMETER_NAME.sellQuantile],
          trainingStart: planned?.training.start_date ?? current.training_start ?? undefined,
          trainingEnd: planned?.training.end_date ?? current.training_end ?? undefined,
        };
  const labelPreview = useLabelThresholdPreview(labelPreviewQuery);
  const labelPreviewPlaceholder =
    current === null
      ? COPY_ML.labels.thresholdNeedsVersion
      : COPY_ML.labels.thresholdUnavailable;
  const isDiscretized = learnerEntry?.extra[LEARNER_EXTRA_REQUIRES_DISCRETIZATION] === true;
  const nextVersionNumber = current === null ? FIRST_VERSION : current.version_number + NEXT;
  const searchDetail = search.data;
  const newestDetail = newestSearch.data;
  const isScoring = newestDetail !== undefined && isSearchScoring(newestDetail);
  const isSelectedScoring = searchDetail !== undefined && isSearchScoring(searchDetail);
  const isEdited = isMlDraftEdited(draft, current, configDefaults);
  const selectedMethod = searchMethods.options.find((option) => option.searchKey === searchKey);
  const grid = useCandidateGrid(selectedMethod);
  const confirmedTrial = searchDetail?.trials.find(
    (trial) => trial.id === model.data?.selected_trial_id,
  );

  const onSelectIndicators = (selected: IndicatorSelection[]) => {
    update('indicators', selected);
  };

  const onSave = () => {
    addVersion.mutate({
      strategyId: strategy.id,
      seed: draft.seed,
      config: mlConfigOf(draft, isDiscretized),
      allowShort: draft.allowShort,
      ...(planned === null
        ? {}
        : {
            periods: {
              trainingStart: planned.training.start_date,
              trainingEnd: planned.training.end_date,
              validationStart: planned.validation.start_date,
              validationEnd: planned.validation.end_date,
            },
          }),
    });
  };

  const closeSearchConfiguration = () => {
    setIsConfiguringSearch(false);
  };

  /**
   * Launching closes the dialog: the search is queued and what happens to it
   * next is reported on the tab, not in a form whose fields can no longer
   * change it.
   */
  const onStartSearch = () => {
    if (current === null) return;
    startSearch.mutate(
      {
        strategyId: strategy.id,
        versionId: current.id,
        ...(objectiveKey === '' ? {} : { objectiveKey }),
        ...(searchKey === '' ? {} : { searchKey }),
        ...(grid.body === undefined ? {} : { candidateGrid: grid.body }),
      },
      {
        onSuccess: (accepted) => {
          setSearchJobId(accepted.job_id);
          closeSearchConfiguration();
        },
      },
    );
  };

  const closeRunConfiguration = () => {
    setIsConfiguringRun(false);
  };

  /**
   * Queueing closes the dialog, for the same reason the search dialog closes:
   * the job is accepted and what happens to it next is reported on the tab,
   * not in a form whose fields can no longer change it. A refused submit keeps
   * the dialog open, so the error is read beside the fields that caused it.
   */
  const onSubmitRun = () => {
    const body = form.body;
    if (body === null) return;
    submitRun.mutate(body, {
      onSuccess: (accepted) => {
        setAcceptedJobId(accepted.job_id);
        closeRunConfiguration();
      },
    });
  };

  /**
   * A run needs a confirmed model, so the header action is offered only once
   * there is one; the locked tab shows the notice instead.
   */
  const canQueueRun = current !== null && !model.isMissing;

  /* Configuring the next run is a dialog opened from this panel's header, so
     the tab stays the record of the model in use and of the runs themselves
     rather than carrying a form, or an otherwise empty card around a button.
     What the accepted job is doing is reported above the list it will join,
     because the dialog closes on launch. */
  const runsPanel = (
    <>
      <div className="panel">
        <header>
          <h2>{COPY_ML.runs.title}</h2>
          <div className="headact">
            <p>{COPY_ML.runs.subtitle}</p>
            {canQueueRun ? (
              <button
                type="button"
                className="btn quiet"
                aria-haspopup="dialog"
                onClick={() => {
                  setIsConfiguringRun(true);
                }}
              >
                {COPY_ML.run.newRun}
              </button>
            ) : null}
          </div>
        </header>
        {acceptedJobId === null ? null : (
          <div className="body stack">
            <p className="note" role="status">
              {COPY_ML.run.queued(acceptedJobId)}
            </p>
            <JobProgress jobId={acceptedJobId} />
          </div>
        )}
        <AsyncSection
          isPending={runs.isPending}
          error={runs.error}
          data={runs.data}
          isEmpty={(page) => page.items.length === NO_ITEMS}
          emptyMessage={COPY_ML.runs.empty}
          onRetry={() => void runs.refetch()}
        >
          {(page) => (
            <>
              <DataTable
                columns={runColumns}
                rows={page.items}
                rowKey={(row) => String(row.id)}
                caption={COPY_ML.runs.caption}
              />
              <div className="row">
                <CompareRunsLink runs={page.items} label={COPY_ML.runs.compare} />
              </div>
            </>
          )}
        </AsyncSection>
      </div>
    </>
  );

  return (
    <section className="screen">
      <p className="crumb">
        <Link to={ROUTES.strategies}>{COPY_ML.crumb}</Link> / {strategy.name}
      </p>
      <ScreenHead
        title={strategy.name}
        lead={COPY_ML.lead}
        actions={
          <>
            <button
              type="button"
              className="btn"
              disabled={!isEdited}
              onClick={() => {
                resetTo(
                  current === null
                    ? emptyMlDraft(configDefaults)
                    : mlDraftFromVersion(current, configDefaults),
                );
              }}
            >
              {current === null
                ? COPY_ML.revertNothing
                : COPY_ML.revertTo(current.version_number)}
            </button>
            <button
              type="button"
              className="btn primary"
              disabled={addVersion.isPending || draft.learnerKey === '' || !isEdited}
              onClick={onSave}
            >
              {COPY_ML.saveAs(nextVersionNumber)}
            </button>
          </>
        }
      />

      <p className="hint">
        {current === null
          ? COPY_ML.revertHintNothing
          : COPY_ML.revertHint(current.version_number)}
      </p>

      <StrategyFlow steps={flowStepsOf(current, newestDetail, model.data)} />

      {addVersion.error === null ? null : <ErrorState error={addVersion.error} />}

      <div className="tabset">
        <TabStrip
          tabs={[
            { id: ML_TAB.periods, label: COPY_ML.tabPeriods },
            { id: ML_TAB.data, label: COPY_ML.tabData },
            { id: ML_TAB.learner, label: COPY_ML.tabLearner },
            {
              id: ML_TAB.search,
              label: COPY_ML.tabSearch,
              badge: formatCount(searches.data?.total),
            },
            {
              id: ML_TAB.backtest,
              label: COPY_ML.tabBacktest,
              badge: formatCount(runs.data?.total),
            },
          ]}
          activeId={activeTab}
          onSelect={setActiveTab}
          label={COPY_ML.tabsLabel}
        />

        <TabPane tabId={ML_TAB.periods} activeId={activeTab}>
          {current === null ? null : (
            <SavedPeriodsPanel version={current} planned={versionPeriods.planned} />
          )}

          <div className="panel">
            <header>
              <h2>{COPY_ML.periods.title}</h2>
              <p>{COPY_ML.periods.subtitle}</p>
            </header>
            <div className="body">
              {strategy.symbol === null || strategy.symbol === undefined ? (
                <p className="note warnnote">{COPY_ML.periods.needsSymbol}</p>
              ) : isPeriodSetReady(span) ? (
                <>
                  <AsyncSection
                    isPending={periodSet.isPending}
                    error={periodSet.error}
                    data={periodSet.data}
                    emptyMessage={COPY_ML.periods.empty}
                    onRetry={() => void periodSet.refetch()}
                  >
                    {(plan) => <PeriodRibbon periodSet={plan} />}
                  </AsyncSection>
                  <p className="hint">{COPY_ML.periods.datasetTitle}</p>
                  <AsyncSection
                    isPending={periodCoverage.isPending}
                    error={periodCoverage.error}
                    data={periodCoverage.data}
                    emptyMessage={COPY_BUILDER.run.planUnknown}
                    onRetry={() => void periodCoverage.refetch()}
                    skeletonRows={PLAN_SKELETON_ROWS}
                  >
                    {(ready) => <DatasetCoverageNote plan={ready} />}
                  </AsyncSection>
                </>
              ) : (
                <p className="note">{COPY_ML.periods.needsRange}</p>
              )}

              <div className="row">
                <div className="field">
                  <label htmlFor="ml-first-session">{COPY_ML.periods.firstSessionLabel}</label>
                  <input
                    id="ml-first-session"
                    type="date"
                    value={draft.firstSession}
                    onChange={(event) => {
                      update('firstSession', event.target.value);
                    }}
                  />
                </div>
                <div className="field">
                  <label htmlFor="ml-last-session">{COPY_ML.periods.lastSessionLabel}</label>
                  <input
                    id="ml-last-session"
                    type="date"
                    value={draft.lastSession}
                    onChange={(event) => {
                      update('lastSession', event.target.value);
                    }}
                  />
                </div>
                <div className="field">
                  <label htmlFor="ml-split">{COPY_ML.periods.splitLabel}</label>
                  <select
                    id="ml-split"
                    value={draft.splitKey}
                    onChange={(event) => {
                      update('splitKey', event.target.value);
                    }}
                  >
                    {SPLIT_KEYS.map((key) => (
                      <option key={key} value={key}>
                        {COPY_ML.splitLabels[key] ?? key}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {isCustomSplit(draft) ? (
                <div className="row">
                  <PeriodCutField
                    fieldId="ml-training-end"
                    label={COPY_ML.periods.trainingEndLabel}
                    value={draft.trainingEnd}
                    firstSession={draft.firstSession}
                    lastSession={draft.lastSession}
                    error={boundMessages.trainingEnd}
                    onChange={(date) => {
                      update('trainingEnd', date);
                    }}
                  />
                  <PeriodCutField
                    fieldId="ml-validation-end"
                    label={COPY_ML.periods.validationEndLabel}
                    value={draft.validationEnd}
                    firstSession={draft.firstSession}
                    lastSession={draft.lastSession}
                    error={boundMessages.validationEnd}
                    onChange={(date) => {
                      update('validationEnd', date);
                    }}
                  />
                  <span className="hint">{COPY_ML.periods.customHint}</span>
                </div>
              ) : null}
            </div>
          </div>
        </TabPane>

        <TabPane tabId={ML_TAB.data} activeId={activeTab}>
          <div className="cols two">
            <div className="stack">
              <AsyncSection
                isPending={indicators.isPending}
                error={indicators.error}
                data={indicators.data}
                isEmpty={(page) => page.items.length === NO_ITEMS}
                emptyMessage={COPY_ML.features.empty}
                onRetry={() => void indicators.refetch()}
              >
                {(page) => (
                  <IndicatorSelectionPanel
                    entries={page.items}
                    selected={draft.indicators}
                    onChange={onSelectIndicators}
                    isStalePinned={false}
                  />
                )}
              </AsyncSection>
              <p className="hint">{COPY_ML.features.registryHint}</p>
            </div>

            {/* Top-aligned, because the taller feature column beside it would
                otherwise stretch this panel into empty space. */}
            <div className="panel top">
              <header>
                <h2>{COPY_ML.labels.title}</h2>
                <p>{COPY_ML.labels.subtitle}</p>
              </header>
              <div className="body">
                {/* The label select and its parameters are one set of equal
                    fields, so they are laid out on a track rather than left to
                    wrap at whatever width each one asks for. */}
                <div className="row even">
                  <CatalogSelect
                    catalog="label-builders"
                    value={draft.labelBuilderKey}
                    onChange={(key) => {
                      update('labelBuilderKey', key);
                    }}
                    label={COPY_ML.labels.builderLabel}
                  />
                  {(labelEntry?.parameters ?? []).map((spec) => {
                    const control = (
                      <ParameterControl
                        spec={spec}
                        value={draft.labelParameters[spec.name] ?? spec.default}
                        isModified={spec.name in draft.labelParameters}
                        onChange={(typed) => {
                          setLabelParameter(spec.name, Number(typed));
                        }}
                        onReset={() => {
                          clearLabelParameter(spec.name);
                        }}
                      />
                    );
                    if (!QUANTILE_PARAMETER_NAMES.includes(spec.name)) {
                      return <Fragment key={spec.name}>{control}</Fragment>;
                    }
                    /* One grid cell still, so the track keeps every field on
                       the same width and the labels on one line. */
                    return (
                      <div className="cell" key={spec.name}>
                        {control}
                        <LabelThresholdReadout
                          parameterName={spec.name}
                          preview={labelPreview.data}
                          isLoading={labelPreview.isFetching}
                          placeholder={labelPreviewPlaceholder}
                        />
                      </div>
                    );
                  })}
                </div>
                {labelPreview.data?.is_available === true ? (
                  /* Once, under both cells: the span qualifies the pair, and a
                     sentence inside a cell would widen the grid track. */
                  <p className="trainingspan">
                    {COPY_ML.labels.thresholdSpanNote(
                      formatRange(
                        labelPreview.data.training_start,
                        labelPreview.data.training_end,
                      ),
                    )}
                  </p>
                ) : null}
                <p className="note">{COPY_ML.labels.note}</p>
              </div>
            </div>
          </div>

          <div className="panel">
            <header>
              <h2>{COPY_ML.labels.signalTitle}</h2>
              <p>{COPY_ML.labels.signalSubtitle}</p>
            </header>
            <div className="body">
              <div className="row">
                <div className="field">
                  <label htmlFor="ml-confidence">{COPY_ML.labels.minimumConfidenceLabel}</label>
                  <input
                    id="ml-confidence"
                    type="number"
                    value={String(draft.minimumConfidence)}
                    onChange={(event) => {
                      update('minimumConfidence', Number(event.target.value));
                    }}
                  />
                  <span className="hint">{COPY_ML.labels.minimumConfidenceHint}</span>
                </div>
                <div className="field">
                  <label htmlFor="ml-holding-days">
                    {COPY_ML.labels.minimumHoldingDaysLabel}
                  </label>
                  <input
                    id="ml-holding-days"
                    type="number"
                    value={String(draft.minimumHoldingDays)}
                    onChange={(event) => {
                      update('minimumHoldingDays', Number(event.target.value));
                    }}
                  />
                  <span className="hint">{COPY_ML.labels.minimumHoldingDaysHint}</span>
                </div>
                <label className="field" htmlFor="ml-allow-short">
                  <span>{COPY.builder.allowShortLabel}</span>
                  <input
                    id="ml-allow-short"
                    type="checkbox"
                    checked={draft.allowShort}
                    onChange={(event) => {
                      update('allowShort', event.target.checked);
                    }}
                  />
                </label>
              </div>
              <p className="note">{COPY_ML.labels.signalNote}</p>
            </div>
          </div>
        </TabPane>

        <TabPane tabId={ML_TAB.learner} activeId={activeTab}>
          {/* One column, because the tab holds one panel: the second column of
              a two-column grid would only stretch this one across it. */}
          <div className="cols single">
            <div className="panel">
              <header>
                <h2>{COPY_ML.learner.title}</h2>
                <p>{COPY_ML.learner.subtitle}</p>
              </header>
              <div className="body stack">
                <CatalogSelect
                  catalog="learners"
                  value={draft.learnerKey}
                  onChange={(key) => {
                    update('learnerKey', key);
                  }}
                  label={COPY_ML.learner.familyLabel}
                />
                <div className="row">
                  {(learnerEntry?.parameters ?? []).map((spec) => (
                    <ParameterControl
                      key={spec.name}
                      spec={spec}
                      value={draft.learnerParameters[spec.name] ?? spec.default}
                      isModified={spec.name in draft.learnerParameters}
                      onChange={(typed) => {
                        setLearnerParameter(spec.name, Number(typed));
                      }}
                      onReset={() => {
                        clearLearnerParameter(spec.name);
                      }}
                    />
                  ))}
                </div>
                {/* A family that reads values has no states to bin, so the
                    field is absent rather than present and dead. */}
                {isDiscretized ? (
                  <div className="field">
                    <label htmlFor="ml-bins">{COPY_ML.learner.binCountLabel}</label>
                    <input
                      id="ml-bins"
                      type="number"
                      value={String(draft.binCount)}
                      onChange={(event) => {
                        update('binCount', Number(event.target.value));
                      }}
                    />
                    <span className="hint">{COPY_ML.learner.binCountEnabledHint}</span>
                  </div>
                ) : null}
                <div className="field">
                  <label htmlFor="ml-seed">{COPY_ML.learner.seedLabel}</label>
                  <input
                    id="ml-seed"
                    type="number"
                    value={String(draft.seed)}
                    onChange={(event) => {
                      update('seed', Number(event.target.value));
                    }}
                  />
                  <span className="hint">{COPY_ML.learner.seedHint}</span>
                </div>
              </div>
            </div>
          </div>
        </TabPane>

        <TabPane tabId={ML_TAB.search} activeId={activeTab}>
          {/* The tab is the record of what has been searched; configuring the
              next search is a dialog, so the list is not pushed under a form
              that is only used once per search. */}
          <div className="panel">
            <header>
              <h2>{COPY_ML.history.title}</h2>
              <p>{COPY_ML.history.subtitle}</p>
            </header>
            <div className="body stack">
              <div className="row">
                <button
                  type="button"
                  className="btn primary"
                  aria-haspopup="dialog"
                  disabled={current === null}
                  onClick={() => {
                    setIsConfiguringSearch(true);
                  }}
                >
                  {COPY_ML.search.newSearch}
                </button>
                {current === null ? (
                  <span className="hint">{COPY_ML.search.needsVersion}</span>
                ) : null}
              </div>

              {/* What is running now, on the tab rather than only in the
                  dialog: the dialog closes on launch, and the thing a person
                  comes back to this tab for is whether it has finished. */}
              {isScoring ? (
                <div className="row">
                  <span className="chip run">
                    <i className="dot" aria-hidden="true" />
                    {COPY_ML.search.running}
                  </span>
                  <span className="k">{COPY_ML.history.selectLabel(newestDetail.id)}</span>
                  <span
                    className="prog"
                    role="progressbar"
                    aria-valuenow={scoredCount(newestDetail)}
                    aria-valuemin={SCORED_NONE}
                    aria-valuemax={newestDetail.candidate_count}
                    aria-label={COPY_ML.search.progressLabel(
                      scoredCount(newestDetail),
                      newestDetail.candidate_count,
                    )}
                  >
                    <i style={{ width: scoredWidth(newestDetail) }} />
                  </span>
                  <span className="num">
                    {COPY_ML.search.progressCounts(
                      scoredCount(newestDetail),
                      newestDetail.candidate_count,
                    )}
                  </span>
                  {searchJobId === null ? null : (
                    <button
                      type="button"
                      className="btn sm"
                      disabled={cancelJob.isPending}
                      onClick={() => {
                        cancelJob.mutate(searchJobId);
                      }}
                    >
                      {cancelJob.isPending ? COPY_ML.search.cancelling : COPY_ML.search.cancel}
                    </button>
                  )}
                </div>
              ) : null}

              {startSearch.error === null ? null : <ErrorState error={startSearch.error} />}
              {cancelJob.error === null ? null : <ErrorState error={cancelJob.error} />}
            </div>
            <AsyncSection
              isPending={searches.isPending}
              error={searches.error}
              data={searches.data}
              isEmpty={(page) => page.items.length === NO_ITEMS}
              emptyMessage={COPY_ML.history.empty}
              onRetry={() => void searches.refetch()}
            >
              {(page) => (
                <SearchHistoryTable
                  searches={page.items}
                  selectedId={pickedSearchId}
                  onSelect={setPickedSearchId}
                />
              )}
            </AsyncSection>
          </div>

          <p className="note">{COPY_ML.search.jobsNote}</p>

          {isConfiguringSearch ? (
            <ModalDialog
              title={COPY_ML.search.configureTitle}
              subtitle={COPY_ML.search.configureSubtitle}
              onClose={closeSearchConfiguration}
              footer={
                <>
                  {current === null ? (
                    <span className="left">{COPY_ML.search.needsVersion}</span>
                  ) : null}
                  <button type="button" className="btn" onClick={closeSearchConfiguration}>
                    {COPY_ML.trials.close}
                  </button>
                  <button
                    type="button"
                    className="btn primary"
                    disabled={current === null || startSearch.isPending || !grid.isValid}
                    onClick={onStartSearch}
                  >
                    {startSearch.isPending ? COPY_ML.search.starting : COPY_ML.search.start}
                  </button>
                </>
              }
            >
              <div className="stack">
                <div className="row even">
                  <SearchMethodSelect
                    options={searchMethods.options}
                    value={searchKey}
                    onChange={setSearchKey}
                    label={COPY_ML.search.methodLabel}
                    isPending={searchMethods.isPending}
                    error={searchMethods.error}
                    onRetry={searchMethods.refetch}
                  />
                  <CatalogSelect
                    catalog="metrics"
                    value={objectiveKey}
                    onChange={setObjectiveKey}
                    label={COPY_ML.search.objectiveLabel}
                  />
                </div>

                {grid.fields.length === NO_ITEMS ? (
                  <p className="note">{COPY_ML.grid.none}</p>
                ) : (
                  <CandidateGridEditor
                    fields={grid.fields}
                    specs={searchLearnerEntry?.parameters ?? []}
                    repeatCount={selectedMethod?.repeatCount ?? SINGLE_FIT_PER_CANDIDATE}
                    candidateCount={grid.candidateCount}
                    isEdited={grid.isEdited}
                    onChange={grid.setField}
                    onReset={grid.resetToDefaults}
                  />
                )}
              </div>
            </ModalDialog>
          ) : null}

          {pickedSearchId === null ? null : (
            <TrialsDialog
              searchRunId={pickedSearchId}
              detail={searchDetail}
              isPending={search.isPending}
              error={search.error}
              isScoring={isSelectedScoring}
              confirmPath={gatePath(strategy.id, pickedSearchId)}
              onRetry={() => void search.refetch()}
              onClose={() => {
                setPickedSearchId(null);
              }}
            />
          )}
        </TabPane>

        <TabPane tabId={ML_TAB.backtest} activeId={activeTab}>
          {!canQueueRun ? (
            <div className="panel locked">
              <header>
                <h2>
                  {current === null
                    ? COPY_ML.locked.noVersionTitle
                    : COPY_ML.locked.title(current.version_number)}
                </h2>
                <p>
                  {current === null
                    ? COPY_ML.locked.noVersionSubtitle
                    : COPY_ML.locked.subtitle}
                </p>
              </header>
              <div className="body stack">
                <StrategyFlow steps={lockedFlowStepsOf(current)} />
                <p className="note warnnote" role="alert">
                  {current === null
                    ? COPY_ML.locked.noVersionWarning
                    : COPY_ML.locked.warning(current.version_number)}
                </p>
                {current === null ? null : (
                  <div className="row">
                    <button
                      type="button"
                      className="btn sm primary"
                      onClick={() => {
                        setActiveTab(ML_TAB.search);
                      }}
                    >
                      {COPY_ML.search.startFor(current.version_number)}
                    </button>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <AsyncSection
              isPending={model.isPending}
              error={model.error}
              data={model.data}
              emptyMessage={COPY_ML.model.missing}
              onRetry={() => void model.refetch()}
            >
              {(trained) => (
                <>
                  <ModelInUsePanel
                    model={trained}
                    validationScore={confirmedTrial?.objective_mean ?? null}
                    seed={current.seed}
                  />
                </>
              )}
            </AsyncSection>
          )}

          {isConfiguringRun ? (
            <ModalDialog
              title={COPY_ML.run.title}
              subtitle={COPY_ML.run.subtitle}
              isNarrow
              onClose={closeRunConfiguration}
              footer={
                <>
                  <span className="left">
                    {form.isReady ? COPY_ML.run.ready : COPY_ML.run.needsPeriod}
                  </span>
                  <button type="button" className="btn" onClick={closeRunConfiguration}>
                    {COPY_ML.trials.close}
                  </button>
                  <button
                    type="button"
                    className="btn primary"
                    disabled={!form.isReady || submitRun.isPending}
                    onClick={onSubmitRun}
                  >
                    {submitRun.isPending ? COPY_ML.run.submitting : COPY_ML.run.submit}
                  </button>
                </>
              }
            >
              <div className="stack">
                <PeriodRunForm form={form} />
                {submitRun.error === null ? null : <ErrorState error={submitRun.error} />}
              </div>
            </ModalDialog>
          ) : null}

          {runsPanel}
        </TabPane>
      </div>
    </section>
  );
};

export const MlBuilderPage = () => {
  const params = useParams();
  const navigate = useNavigate();
  const strategyId = params.strategyId === undefined ? null : Number(params.strategyId);
  const strategy = useStrategy(strategyId);
  /**
   * Read for one thing: the ML kind's own config defaults, which the draft
   * starts from. Awaited beside the strategy rather than defaulted locally,
   * because a second copy of a default in this app is what drifts.
   */
  const strategyKinds = useCatalog('strategy-kinds');
  /**
   * Held stable across renders: the builder reads it in an effect, so a fresh
   * object every render would reload the draft over what was being typed.
   * `undefined` is the one state AsyncSection turns into an error, which is
   * what an answer missing the defaults is.
   */
  const configDefaults = useMemo(
    () =>
      strategyKinds.data === undefined
        ? undefined
        : (mlConfigDefaultsOf(strategyKinds.data.items) ?? undefined),
    [strategyKinds.data],
  );
  const symbols = useSymbols();
  const createStrategy = useCreateStrategy();

  if (strategyId === null) {
    return (
      <section className="screen">
        <p className="crumb">
          <Link to={ROUTES.strategies}>{COPY_ML.crumb}</Link>
        </p>
        <ScreenHead title={COPY.strategies.newMl} lead={COPY_ML.saveFirst} />
        <StrategyBasicsPanel
          symbols={symbols.data?.items ?? []}
          isCreating={createStrategy.isPending}
          error={createStrategy.error}
          onCreate={(name, symbolId, seed) => {
            createStrategy.mutate(
              { name, kind: STRATEGY_KIND.ml, symbolId, seed },
              {
                onSuccess: (created) => {
                  void navigate(mlBuilderPath(created.id));
                },
              },
            );
          }}
        />
      </section>
    );
  }

  return (
    <AsyncSection
      isPending={strategy.isPending}
      error={strategy.error}
      data={strategy.data}
      emptyMessage={COPY.strategies.empty}
      onRetry={() => void strategy.refetch()}
    >
      {(detail) => (
        <AsyncSection
          isPending={strategyKinds.isPending}
          error={strategyKinds.error}
          data={configDefaults}
          emptyMessage={COPY_INDICATORS.catalogEmpty}
          onRetry={() => void strategyKinds.refetch()}
        >
          {(defaults) => <MlBuilder strategy={detail} configDefaults={defaults} />}
        </AsyncSection>
      )}
    </AsyncSection>
  );
};
