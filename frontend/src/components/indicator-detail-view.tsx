/**
 * One indicator's four tabs, its draft and its two writes (S-12.4, R-6).
 *
 * The screen mounts this with the indicator key as its `key`, so opening
 * another indicator is a fresh mount: the draft belongs to the indicator being
 * read, and react-router would otherwise reuse the instance and carry one
 * indicator's typed parameters onto the next.
 */
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { AsyncSection } from './async-section';
import { ErrorState } from './error-state';
import { IndicatorOverviewPane } from './indicator-overview-pane';
import { IndicatorParametersPane } from './indicator-parameters-pane';
import { IndicatorStrategiesPane } from './indicator-strategies-pane';
import { IndicatorVersionsPane } from './indicator-versions-pane';
import { ScreenHead } from './screen-head';
import { TabPane } from './tab-pane';
import { TabStrip } from './tab-strip';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import { ROUTES } from '@/constants/routes';
import {
  useDeleteIndicatorVersion,
  useIndicatorDetail,
  useIndicatorDraft,
  useIndicatorStrategies,
  useIndicatorVersions,
  useSaveIndicatorVersion,
} from '@/hooks/use-indicator-detail';
import type { IndicatorDetail } from '@/types/domain';

const NEXT_VERSION_STEP = 1;

const TAB_OVERVIEW = 'indicator-overview';
const TAB_PARAMETERS = 'indicator-parameters';
const TAB_VERSIONS = 'indicator-versions';
const TAB_STRATEGIES = 'indicator-strategies';

interface IndicatorDetailViewProps {
  indicatorKey: string;
}

export const IndicatorDetailView = ({ indicatorKey }: IndicatorDetailViewProps) => {
  const [openTab, setOpenTab] = useState<string>(TAB_OVERVIEW);

  const detail = useIndicatorDetail(indicatorKey);
  const versions = useIndicatorVersions(indicatorKey);
  const strategies = useIndicatorStrategies(indicatorKey);
  const draft = useIndicatorDraft(detail.data);
  const save = useSaveIndicatorVersion(indicatorKey, draft.reset);
  const remove = useDeleteIndicatorVersion(indicatorKey);

  return (
    <AsyncSection<IndicatorDetail>
      isPending={detail.isPending}
      error={detail.error}
      data={detail.data}
      emptyMessage={COPY_INDICATORS.detailEmpty}
      onRetry={() => void detail.refetch()}
    >
      {(indicator) => {
        const nextVersion = indicator.version_count + NEXT_VERSION_STEP;
        return (
          <>
            <p className="crumb">{`${COPY_INDICATORS.breadcrumb} / ${indicator.label}`}</p>
            <ScreenHead
              title={indicator.label}
              lead={indicator.description}
              actions={
                <>
                  <Link className="btn" to={ROUTES.tickers}>
                    {COPY_INDICATORS.plotAction}
                  </Link>
                  <button
                    type="button"
                    className="btn primary"
                    disabled={!draft.hasChanges || !draft.isValid || save.isPending}
                    onClick={() => {
                      save.mutate({
                        parameterChoices: draft.parameterChoices,
                        notes: draft.notes,
                      });
                    }}
                  >
                    {save.isPending
                      ? COPY_INDICATORS.saving
                      : COPY_INDICATORS.saveAsVersion(nextVersion)}
                  </button>
                </>
              }
            />

            {save.isError ? <ErrorState error={save.error} /> : null}
            {remove.isError ? <ErrorState error={remove.error} /> : null}

            <div className="tabset">
              <TabStrip
                tabs={[
                  { id: TAB_OVERVIEW, label: COPY_INDICATORS.tabs.overview },
                  { id: TAB_PARAMETERS, label: COPY_INDICATORS.tabs.parameters },
                  {
                    id: TAB_VERSIONS,
                    label: COPY_INDICATORS.tabs.versions,
                    badge: String(indicator.version_count),
                  },
                  {
                    id: TAB_STRATEGIES,
                    label: COPY_INDICATORS.tabs.strategies,
                    badge: String(indicator.pinned_by_count),
                  },
                ]}
                activeId={openTab}
                onSelect={setOpenTab}
                label={COPY_INDICATORS.tabsLabel(indicator.label)}
              />

              <TabPane tabId={TAB_OVERVIEW} activeId={openTab}>
                <IndicatorOverviewPane detail={indicator} draft={draft} />
              </TabPane>

              <TabPane tabId={TAB_PARAMETERS} activeId={openTab}>
                <IndicatorParametersPane
                  detail={indicator}
                  draft={draft}
                  nextVersion={nextVersion}
                />
              </TabPane>

              <TabPane tabId={TAB_VERSIONS} activeId={openTab}>
                <IndicatorVersionsPane
                  versions={versions}
                  deletingVersion={remove.isPending ? remove.variables : undefined}
                  onDelete={(versionNumber) => {
                    remove.mutate(versionNumber);
                  }}
                />
              </TabPane>

              <TabPane tabId={TAB_STRATEGIES} activeId={openTab}>
                <IndicatorStrategiesPane strategies={strategies} />
              </TabPane>
            </div>
          </>
        );
      }}
    </AsyncSection>
  );
};
