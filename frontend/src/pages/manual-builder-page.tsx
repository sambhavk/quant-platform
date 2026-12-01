/**
 * Manual strategy builder (s-build-manual, S-12.4).
 *
 * The rules in front of the person are a draft until Save writes a new
 * version, and the Backtest tab offers saved versions only. That is the whole
 * promise of the screen: a result can always be traced to rules that have not
 * changed since it ran (R-9).
 */
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { ErrorState } from '@/components/error-state';
import { ManualBacktestTab } from '@/components/manual-backtest-tab';
import { ManualRulesTab } from '@/components/manual-rules-tab';
import { ScreenHead } from '@/components/screen-head';
import { StrategyBasicsPanel } from '@/components/strategy-basics-panel';
import { StrategyFlow, type FlowStep } from '@/components/strategy-flow';
import { TabPane } from '@/components/tab-pane';
import { TabStrip } from '@/components/tab-strip';
import { STRATEGY_KIND } from '@/constants/config';
import { COPY } from '@/constants/copy';
import { COPY_BUILDER } from '@/constants/copy-builder';
import { DEFAULT_RUN_ORDER_KEY } from '@/constants/copy-runs';
import { formatCount, formatMoment } from '@/constants/formats';
import { ROUTES, manualBuilderPath } from '@/constants/routes';
import { useBacktestForm } from '@/hooks/use-backtest-form';
import { useIndicators } from '@/hooks/use-indicators';
import { useManualBuilderView } from '@/hooks/use-manual-builder-view';
import {
  emptyManualDraft,
  manualConfigOf,
  manualDraftFromVersion,
  useManualDraft,
  type ManualDraft,
} from '@/hooks/use-manual-draft';
import { useRuns } from '@/hooks/use-runs';
import { useAddStrategyVersion, useCreateStrategy, useStrategy } from '@/hooks/use-strategies';
import { useSubmitRun } from '@/hooks/use-submit-run';
import { useSymbols } from '@/hooks/use-symbols';
import type { StrategyDetail, StrategyVersion } from '@/types/domain';

const TAB_RULES = 'man-rules';
const TAB_BACKTEST = 'man-backtest';
const FIRST_VERSION = 1;
const NEXT = 1;
const NO_PROBLEMS = 0;

const flowStepsOf = (
  current: StrategyVersion | null,
  nextVersionNumber: number,
): readonly FlowStep[] => [
  current === null
    ? {
        state: 'blocked',
        title: COPY_BUILDER.flow.nothingSavedTitle,
        detail: COPY_BUILDER.flow.nothingSavedDetail,
      }
    : {
        state: 'done',
        title: COPY_BUILDER.flow.savedTitle(current.version_number),
        detail: formatMoment(current.created_at),
      },
  {
    state: current === null ? 'blocked' : 'ready',
    title: COPY_BUILDER.flow.runnableTitle,
    detail: COPY_BUILDER.flow.runnableDetail,
  },
  {
    state: 'blocked',
    title: COPY_BUILDER.flow.draftTitle(nextVersionNumber),
    detail: COPY_BUILDER.flow.draftDetail,
  },
];

interface BuilderProps {
  strategy: StrategyDetail;
  initialDraft: ManualDraft;
  activeTab: string;
  onTabChange: (tabId: string) => void;
}

/**
 * Mounted under a key of the saved version's id, so the draft is seeded from
 * that version in its first render rather than arriving through an effect.
 *
 * Which tab is open is therefore not held here: saving a version remounts this
 * component, and a person who saves from one tab must not be returned to
 * another one. The draft and the id of a run just enqueued do belong to the
 * version, and are reset by that remount on purpose.
 */
const ManualBuilder = ({ strategy, initialDraft, activeTab, onTabChange }: BuilderProps) => {
  const [acceptedJobId, setAcceptedJobId] = useState<number | null>(null);
  const { draft, setDraft } = useManualDraft(initialDraft);
  const indicators = useIndicators();
  const view = useManualBuilderView(draft, indicators.data?.items ?? []);
  const addVersion = useAddStrategyVersion();
  const submitRun = useSubmitRun();
  const current = strategy.current_version ?? null;
  const runs = useRuns({
    strategyId: strategy.id,
    period: null,
    orderBy: DEFAULT_RUN_ORDER_KEY,
  });
  const form = useBacktestForm(strategy.versions, strategy.symbol ?? null);
  const nextVersionNumber = current === null ? FIRST_VERSION : current.version_number + NEXT;
  const canSave = view.problems.length === NO_PROBLEMS && view.operators.error === null;

  return (
    <section className="screen">
      <p className="crumb">
        <Link to={ROUTES.strategies}>{COPY_BUILDER.crumb}</Link> / {strategy.name}
      </p>
      <ScreenHead
        title={strategy.name}
        lead={COPY_BUILDER.manualLead}
        actions={
          <>
            <button
              type="button"
              className="btn"
              onClick={() => {
                setDraft(initialDraft);
              }}
            >
              {COPY_BUILDER.discardDraft}
            </button>
            <button
              type="button"
              className="btn primary"
              disabled={!canSave || addVersion.isPending}
              onClick={() => {
                addVersion.mutate({
                  strategyId: strategy.id,
                  seed: draft.seed,
                  config: manualConfigOf(draft),
                  allowShort: draft.allowShort,
                });
              }}
            >
              {COPY_BUILDER.saveAs(nextVersionNumber)}
            </button>
          </>
        }
      />

      <StrategyFlow steps={flowStepsOf(current, nextVersionNumber)} />

      {addVersion.error === null ? null : <ErrorState error={addVersion.error} />}
      {canSave ? null : (
        <div className="panel">
          <div className="body stack">
            <p className="note warnnote" role="status">
              {COPY_BUILDER.rules.cannotSave}
            </p>
            <ul>
              {view.problems.map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <div className="tabset">
        <TabStrip
          tabs={[
            { id: TAB_RULES, label: COPY_BUILDER.tabRules },
            {
              id: TAB_BACKTEST,
              label: COPY_BUILDER.tabBacktest,
              badge: formatCount(runs.data?.total),
            },
          ]}
          activeId={activeTab}
          onSelect={onTabChange}
          label={COPY_BUILDER.tabsLabel}
        />

        <TabPane tabId={TAB_RULES} activeId={activeTab}>
          <ManualRulesTab
            draft={draft}
            view={view}
            indicators={indicators}
            onChange={setDraft}
          />
        </TabPane>

        <TabPane tabId={TAB_BACKTEST} activeId={activeTab}>
          <ManualBacktestTab
            form={form}
            versions={strategy.versions}
            runs={runs}
            isSubmitting={submitRun.isPending}
            submitError={submitRun.error}
            acceptedJobId={acceptedJobId}
            onSubmit={() => {
              const body = form.body;
              if (body === null) return;
              setAcceptedJobId(null);
              submitRun.mutate(body, {
                onSuccess: (accepted) => {
                  setAcceptedJobId(accepted.job_id);
                },
              });
            }}
          />
        </TabPane>
      </div>
    </section>
  );
};

export const ManualBuilderPage = () => {
  const [activeTab, setActiveTab] = useState(TAB_RULES);
  const params = useParams();
  const navigate = useNavigate();
  const parsed = Number(params.strategyId);
  const strategyId = Number.isInteger(parsed) ? parsed : null;
  const strategy = useStrategy(strategyId);
  const symbols = useSymbols();
  const createStrategy = useCreateStrategy();

  if (strategyId === null) {
    return (
      <section className="screen">
        <p className="crumb">
          <Link to={ROUTES.strategies}>{COPY_BUILDER.crumb}</Link>
        </p>
        <ScreenHead title={COPY.strategies.newManual} lead={COPY_BUILDER.saveFirst} />
        <StrategyBasicsPanel
          symbols={symbols.data?.items ?? []}
          isPending={symbols.isPending}
          loadError={symbols.error}
          isCreating={createStrategy.isPending}
          error={createStrategy.error}
          onCreate={(name, symbolId, seed) => {
            createStrategy.mutate(
              { name, kind: STRATEGY_KIND.manual, symbolId, seed },
              {
                onSuccess: (created) => {
                  void navigate(manualBuilderPath(created.id));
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
        <ManualBuilder
          key={detail.current_version?.id ?? FIRST_VERSION}
          strategy={detail}
          activeTab={activeTab}
          onTabChange={setActiveTab}
          initialDraft={
            detail.current_version
              ? manualDraftFromVersion(detail.current_version)
              : emptyManualDraft()
          }
        />
      )}
    </AsyncSection>
  );
};
