/**
 * The Strategies tab of the indicator detail screen (S-12.4).
 *
 * Every strategy version keeps the indicator configuration it was built
 * against, so this tab answers which ones are behind the active one and links
 * to the builder that could move them forward.
 */
import { Link } from 'react-router-dom';
import { AsyncSection } from './async-section';
import { DataTable, type TableColumn } from './data-table';
import { Panel } from './panel';
import { NO_ITEMS, STRATEGY_KIND } from '@/constants/config';
import { COPY } from '@/constants/copy';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import { formatParameterMap } from '@/constants/formats';
import { manualBuilderPath, mlBuilderPath } from '@/constants/routes';
import type { IndicatorStrategyUsage, Page } from '@/types/domain';
import type { UseQueryResult } from '@tanstack/react-query';

const builderPathFor = (usage: IndicatorStrategyUsage) =>
  usage.strategy_kind === STRATEGY_KIND.manual
    ? manualBuilderPath(usage.strategy_id)
    : mlBuilderPath(usage.strategy_id);

const strategyColumns: readonly TableColumn<IndicatorStrategyUsage>[] = [
  {
    header: COPY_INDICATORS.columns.strategyVersion,
    render: (row) => (
      <Link to={builderPathFor(row)}>
        {row.strategy_name}
        {` ${COPY_INDICATORS.versionLabel(row.strategy_version_number)}`}
      </Link>
    ),
  },
  {
    header: COPY_INDICATORS.columns.kind,
    render: (row) => <span className="chip">{row.strategy_kind}</span>,
  },
  {
    header: COPY_INDICATORS.columns.uses,
    align: 'key',
    render: (row) =>
      COPY_INDICATORS.versionWithParameters(
        row.indicator_config_version_number,
        formatParameterMap(row.parameters),
      ),
  },
  {
    header: COPY_INDICATORS.columns.state,
    render: (row) =>
      row.is_behind_active ? (
        <span className="chip warn">{COPY.indicators.behindActive}</span>
      ) : (
        <span className="chip ok">
          <i className="dot" />
          {COPY.indicators.current}
        </span>
      ),
  },
];

interface IndicatorStrategiesPaneProps {
  strategies: UseQueryResult<Page<IndicatorStrategyUsage>>;
}

export const IndicatorStrategiesPane = ({ strategies }: IndicatorStrategiesPaneProps) => (
  <AsyncSection<Page<IndicatorStrategyUsage>>
    isPending={strategies.isPending}
    error={strategies.error}
    data={strategies.data}
    isEmpty={(page) => page.items.length === NO_ITEMS}
    emptyMessage={COPY_INDICATORS.strategies.empty}
    onRetry={() => void strategies.refetch()}
  >
    {(page) => (
      <Panel
        title={COPY_INDICATORS.strategies.title}
        subtitle={COPY_INDICATORS.strategies.subtitle}
      >
        <DataTable
          columns={strategyColumns}
          rows={page.items}
          rowKey={(row) => String(row.strategy_version_id)}
          caption={COPY_INDICATORS.strategies.caption}
        />
      </Panel>
    )}
  </AsyncSection>
);
