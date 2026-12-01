/**
 * ML model strategy builder (s-build-ml, S-12.5).
 *
 * The whole screen turns on one rule: a version is only runnable once a model
 * has been confirmed for it, because confirming is what picks the model and
 * unseals the test period. So the Backtest tab offers a run form when the
 * version has a model and explains the three missing steps when it does not,
 * and nothing on the other four tabs is fitted - they describe a configuration
 * a search will be asked to score (R-9, S-25.2 G-5).
 */
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { CatalogSelect } from '@/components/catalog-select';
import { DataTable, type TableColumn } from '@/components/data-table';
import { ErrorState } from '@/components/error-state';
import { IndicatorSelectionPanel } from '@/components/indicator-selection-panel';
import { ModelInUsePanel } from '@/components/model-in-use-panel';
import { ParameterControl } from '@/components/parameter-control';
import { PeriodRibbon } from '@/components/period-ribbon';
import { PeriodRunForm } from '@/components/period-run-form';
import { ScreenHead } from '@/components/screen-head';
import { StrategyBasicsPanel } from '@/components/strategy-basics-panel';
import { StrategyFlow, type FlowStep } from '@/components/strategy-flow';
import { TabPane } from '@/components/tab-pane';
import { TabStrip } from '@/components/tab-strip';
import { TrialTable } from '@/components/trial-table';
import { COPY } from '@/constants/copy';
import { COPY_ML } from '@/constants/copy-ml';
import {
  LEARNER_EXTRA_REQUIRES_DISCRETIZATION,
  NO_ITEMS,
  SPLIT_KEYS,
  STRATEGY_KIND,
} from '@/constants/config';
import { DEFAULT_RUN_ORDER_KEY, METRIC_KEY } from '@/constants/copy-runs';
import {
  formatCount,
  formatMoment,
  formatRatio,
  formatSignedPercent,
} from '@/constants/formats';
import { ROUTES, gatePath, mlBuilderPath, runPath } from '@/constants/routes';
import { useCancelJobById } from '@/hooks/use-job-status';
import { useCatalog } from '@/hooks/use-catalog';
import { useIndicators } from '@/hooks/use-indicators';
import {
  emptyMlDraft,
  isCustomSplit,
  mlConfigOf,
  mlDraftFromVersion,
  useMlDraft,
} from '@/hooks/use-ml-draft';
import { isPeriodSetReady, usePeriodSet } from '@/hooks/use-period-set';
import { usePeriodRunForm, useTrainedModel } from '@/hooks/use-period-run-form';
import { useRuns } from '@/hooks/use-runs';
import { useAddStrategyVersion, useCreateStrategy, useStrategy } from '@/hooks/use-strategies';
import {
  isSearchScoring,
  useSearch,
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

const TAB_PERIODS = 'ml-periods';
const TAB_DATA = 'ml-data';
const TAB_LEARNER = 'ml-learner';
const TAB_SEARCH = 'ml-search';
const TAB_BACKTEST = 'ml-backtest';

const FIRST_VERSION = 1;
const NEXT = 1;
const SCORED_NONE = 0;
const PERCENT_SCALE = 100;
const WHOLE_PERCENT = 0;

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

const MlBuilder = ({ strategy }: { strategy: StrategyDetail }) => {
  const [activeTab, setActiveTab] = useState(TAB_PERIODS);
  const [loadedVersionId, setLoadedVersionId] = useState<number | null>(null);
  const [acceptedJobId, setAcceptedJobId] = useState<number | null>(null);
  const [searchJobId, setSearchJobId] = useState<number | null>(null);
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
  } = useMlDraft();

  const current = strategy.current_version ?? null;
  const indicators = useIndicators();
  const learners = useCatalog('learners');
  const labelBuilders = useCatalog('label-builders');
  const searches = useVersionSearches(current?.id ?? null);
  const newestSearchId = searches.data?.items[0]?.id ?? null;
  const search = useSearch(newestSearchId);
  const model = useTrainedModel(strategy.id, current?.id ?? null);
  const addVersion = useAddStrategyVersion();
  const startSearch = useStartSearch();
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
  const periodSet = usePeriodSet(span);
  const planned: PeriodSet | null = periodSet.data ?? null;
  const form = usePeriodRunForm(current, planned);

  useEffect(() => {
    if (current !== null && current.id !== loadedVersionId) {
      resetTo(mlDraftFromVersion(current));
      setLoadedVersionId(current.id);
    }
  }, [current, loadedVersionId, resetTo]);

  const learnerEntry = (learners.data?.items ?? []).find(
    (entry) => entry.key === draft.learnerKey,
  );
  const labelEntry = (labelBuilders.data?.items ?? []).find(
    (entry) => entry.key === draft.labelBuilderKey,
  );
  const isDiscretized = learnerEntry?.extra[LEARNER_EXTRA_REQUIRES_DISCRETIZATION] === true;
  const nextVersionNumber = current === null ? FIRST_VERSION : current.version_number + NEXT;
  const searchDetail = search.data;
  const isScoring = searchDetail !== undefined && isSearchScoring(searchDetail);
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

  const onStartSearch = () => {
    if (current === null) return;
    startSearch.mutate(
      {
        strategyId: strategy.id,
        versionId: current.id,
        ...(objectiveKey === '' ? {} : { objectiveKey }),
        ...(searchKey === '' ? {} : { searchKey }),
      },
      {
        onSuccess: (accepted) => {
          setSearchJobId(accepted.job_id);
        },
      },
    );
  };

  const runsPanel = (
    <>
      <div className="panel">
        <header>
          <h2>{COPY_ML.runs.title}</h2>
          <p>{COPY_ML.runs.subtitle}</p>
        </header>
        <AsyncSection
          isPending={runs.isPending}
          error={runs.error}
          data={runs.data}
          isEmpty={(page) => page.items.length === NO_ITEMS}
          emptyMessage={COPY_ML.runs.empty}
          onRetry={() => void runs.refetch()}
        >
          {(page) => (
            <DataTable
              columns={runColumns}
              rows={page.items}
              rowKey={(row) => String(row.id)}
              caption={COPY_ML.runs.caption}
            />
          )}
        </AsyncSection>
      </div>
      <div className="row">
        <Link className="btn" to={ROUTES.compare}>
          {COPY_ML.runs.compare}
        </Link>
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
              onClick={() => {
                resetTo(current === null ? emptyMlDraft() : mlDraftFromVersion(current));
              }}
            >
              {current === null
                ? COPY_ML.newVersionFromNothing
                : COPY_ML.newVersionFrom(current.version_number)}
            </button>
            <button
              type="button"
              className="btn primary"
              disabled={addVersion.isPending || draft.learnerKey === ''}
              onClick={onSave}
            >
              {COPY_ML.saveAs(nextVersionNumber)}
            </button>
          </>
        }
      />

      <StrategyFlow steps={flowStepsOf(current, searchDetail, model.data)} />

      {addVersion.error === null ? null : <ErrorState error={addVersion.error} />}

      <div className="tabset">
        <TabStrip
          tabs={[
            { id: TAB_PERIODS, label: COPY_ML.tabPeriods },
            { id: TAB_DATA, label: COPY_ML.tabData },
            { id: TAB_LEARNER, label: COPY_ML.tabLearner },
            {
              id: TAB_SEARCH,
              label: COPY_ML.tabSearch,
              badge: formatCount(searches.data?.total),
            },
            {
              id: TAB_BACKTEST,
              label: COPY_ML.tabBacktest,
              badge: formatCount(runs.data?.total),
            },
          ]}
          activeId={activeTab}
          onSelect={setActiveTab}
          label={COPY_ML.tabsLabel}
        />

        <TabPane tabId={TAB_PERIODS} activeId={activeTab}>
          <div className="panel">
            <header>
              <h2>{COPY_ML.periods.title}</h2>
              <p>{COPY_ML.periods.subtitle}</p>
            </header>
            <div className="body">
              {strategy.symbol === null || strategy.symbol === undefined ? (
                <p className="note warnnote">{COPY_ML.periods.needsSymbol}</p>
              ) : isPeriodSetReady(span) ? (
                <AsyncSection
                  isPending={periodSet.isPending}
                  error={periodSet.error}
                  data={periodSet.data}
                  emptyMessage={COPY_ML.periods.empty}
                  onRetry={() => void periodSet.refetch()}
                >
                  {(plan) => <PeriodRibbon periodSet={plan} />}
                </AsyncSection>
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
                  <div className="field">
                    <label htmlFor="ml-training-end">{COPY_ML.periods.trainingEndLabel}</label>
                    <input
                      id="ml-training-end"
                      type="date"
                      value={draft.trainingEnd}
                      onChange={(event) => {
                        update('trainingEnd', event.target.value);
                      }}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="ml-validation-end">
                      {COPY_ML.periods.validationEndLabel}
                    </label>
                    <input
                      id="ml-validation-end"
                      type="date"
                      value={draft.validationEnd}
                      onChange={(event) => {
                        update('validationEnd', event.target.value);
                      }}
                    />
                  </div>
                  <span className="hint">{COPY_ML.periods.customHint}</span>
                </div>
              ) : null}
            </div>
          </div>
        </TabPane>

        <TabPane tabId={TAB_DATA} activeId={activeTab}>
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

            <div className="panel">
              <header>
                <h2>{COPY_ML.labels.title}</h2>
                <p>{COPY_ML.labels.subtitle}</p>
              </header>
              <div className="body">
                <div className="row">
                  <CatalogSelect
                    catalog="label-builders"
                    value={draft.labelBuilderKey}
                    onChange={(key) => {
                      update('labelBuilderKey', key);
                    }}
                    label={COPY_ML.labels.builderLabel}
                  />
                  {(labelEntry?.parameters ?? []).map((spec) => (
                    <ParameterControl
                      key={spec.name}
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
                  ))}
                </div>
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

        <TabPane tabId={TAB_LEARNER} activeId={activeTab}>
          <div className="cols two">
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
                <div className="field">
                  <label htmlFor="ml-bins">{COPY_ML.learner.binCountLabel}</label>
                  <input
                    id="ml-bins"
                    type="number"
                    value={String(draft.binCount)}
                    disabled={!isDiscretized}
                    onChange={(event) => {
                      update('binCount', Number(event.target.value));
                    }}
                  />
                  <span className="hint">
                    {isDiscretized
                      ? COPY_ML.learner.binCountEnabledHint
                      : COPY_ML.learner.binCountDisabledHint}
                  </span>
                </div>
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

            <div className="panel">
              <header>
                <h2>{COPY_ML.learner.whyTitle}</h2>
              </header>
              <div className="body stack">
                <p className="hint">{COPY_ML.learner.whyHint}</p>
                <p className="note">{COPY_ML.learner.whyNote}</p>
              </div>
            </div>
          </div>
        </TabPane>

        <TabPane tabId={TAB_SEARCH} activeId={activeTab}>
          <div className="panel">
            <header>
              <h2>
                {searchDetail === undefined
                  ? COPY_ML.search.newTitle
                  : COPY_ML.search.title(searchDetail.id)}
              </h2>
              <p>
                {searchDetail === undefined
                  ? COPY_ML.search.newSubtitle
                  : COPY_ML.search.subtitle(
                      searchDetail.learner_key,
                      searchDetail.objective_key,
                    )}
              </p>
            </header>
            <div className="body">
              <div className="row">
                <CatalogSelect
                  catalog="search-methods"
                  value={searchKey}
                  onChange={setSearchKey}
                  label={COPY_ML.search.methodLabel}
                />
                <CatalogSelect
                  catalog="metrics"
                  value={objectiveKey}
                  onChange={setObjectiveKey}
                  label={COPY_ML.search.objectiveLabel}
                />
              </div>

              {searchDetail === undefined ? null : (
                <dl className="readout">
                  <div>
                    <dt>{COPY_ML.search.trialsReadout}</dt>
                    <dd>{formatCount(searchDetail.candidate_count)}</dd>
                  </div>
                  <div>
                    <dt>{COPY_ML.search.repeatsReadout}</dt>
                    <dd>{formatCount(searchDetail.repeat_count)}</dd>
                  </div>
                  <div>
                    <dt>{COPY_ML.search.fitsReadout}</dt>
                    <dd>
                      {formatCount(searchDetail.candidate_count * searchDetail.repeat_count)}
                    </dd>
                  </div>
                </dl>
              )}

              {searchDetail === undefined ? null : (
                <div className="row">
                  <span className={isScoring ? 'chip run' : 'chip ok'}>
                    {isScoring ? <i className="dot" aria-hidden="true" /> : null}
                    {isScoring ? COPY_ML.search.running : COPY_ML.search.scored}
                  </span>
                  <span
                    className="prog"
                    role="progressbar"
                    aria-valuenow={scoredCount(searchDetail)}
                    aria-valuemin={SCORED_NONE}
                    aria-valuemax={searchDetail.candidate_count}
                    aria-label={COPY_ML.search.progressLabel(
                      scoredCount(searchDetail),
                      searchDetail.candidate_count,
                    )}
                  >
                    <i style={{ width: scoredWidth(searchDetail) }} />
                  </span>
                  <span className="num">
                    {COPY_ML.search.progressCounts(
                      scoredCount(searchDetail),
                      searchDetail.candidate_count,
                    )}
                  </span>
                  {isScoring && searchJobId !== null ? (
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
                  ) : null}
                </div>
              )}

              <div className="row">
                <button
                  type="button"
                  className="btn primary"
                  disabled={current === null || startSearch.isPending}
                  onClick={onStartSearch}
                >
                  {startSearch.isPending ? COPY_ML.search.starting : COPY_ML.search.start}
                </button>
                <span className="hint">
                  {current === null
                    ? COPY_ML.search.needsVersion
                    : COPY_ML.search.cancelOnlyThisSession}
                </span>
              </div>

              {startSearch.error === null ? null : <ErrorState error={startSearch.error} />}
              {cancelJob.error === null ? null : <ErrorState error={cancelJob.error} />}
              <p className="note">{COPY_ML.search.note}</p>
            </div>
          </div>

          <div className="panel">
            <header>
              <h2>{COPY_ML.trials.title}</h2>
              <p>{COPY_ML.trials.subtitle}</p>
            </header>
            {newestSearchId === null ? (
              <div className="body">
                <p className="note">{COPY_ML.search.empty}</p>
              </div>
            ) : (
              <AsyncSection
                isPending={search.isPending}
                error={search.error}
                data={searchDetail}
                isEmpty={(detail) =>
                  detail.trials.length === NO_ITEMS && detail.candidate_count === NO_ITEMS
                }
                emptyMessage={COPY_ML.trials.empty}
                onRetry={() => void search.refetch()}
              >
                {(detail) => (
                  <TrialTable
                    trials={detail.trials}
                    candidateCount={detail.candidate_count}
                    standardErrorMultiple={detail.standard_error_multiple}
                  />
                )}
              </AsyncSection>
            )}
          </div>

          <div className="row">
            {newestSearchId !== null && !isScoring ? (
              <Link className="btn primary" to={gatePath(strategy.id, newestSearchId)}>
                {COPY_ML.search.confirm}
              </Link>
            ) : (
              <button type="button" className="btn primary" disabled>
                {COPY_ML.search.confirm}
              </button>
            )}
            <span className="hint">
              {newestSearchId !== null && !isScoring
                ? COPY_ML.search.confirmHint
                : COPY_ML.search.confirmBlockedHint}
            </span>
          </div>
          <p className="note">{COPY_ML.search.jobsNote}</p>
        </TabPane>

        <TabPane tabId={TAB_BACKTEST} activeId={activeTab}>
          {current === null || model.isMissing ? (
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
                        setActiveTab(TAB_SEARCH);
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
                  <PeriodRunForm
                    form={form}
                    isSubmitting={submitRun.isPending}
                    submitError={submitRun.error}
                    acceptedJobId={acceptedJobId}
                    onSubmit={() => {
                      const body = form.body;
                      if (body === null) return;
                      submitRun.mutate(body, {
                        onSuccess: (accepted) => {
                          setAcceptedJobId(accepted.job_id);
                        },
                      });
                    }}
                  />
                </>
              )}
            </AsyncSection>
          )}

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
      {(detail) => <MlBuilder strategy={detail} />}
    </AsyncSection>
  );
};
