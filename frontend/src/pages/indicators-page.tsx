/**
 * Indicators (s-indicators, S-12.4, S-25.2 G-1).
 *
 * One registry for the whole platform. Every column arrives with the page,
 * including how many strategy versions still pin an older configuration, which
 * is the one thing the screen exists to make visible: changing a window here
 * never silently changes a saved strategy.
 */
import { Link } from 'react-router-dom';
import { NO_ITEMS } from '@/constants/config';
import { AsyncSection } from '@/components/async-section';
import { DataTable, type TableColumn } from '@/components/data-table';
import { Panel } from '@/components/panel';
import { ScreenHead } from '@/components/screen-head';
import { COPY } from '@/constants/copy';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import { formatCount, formatMoment, formatParameterMap } from '@/constants/formats';
import { indicatorPath } from '@/constants/routes';
import { useIndicators } from '@/hooks/use-indicators';
import type { IndicatorRegistryEntry, Page } from '@/types/domain';

const NOTHING_PINNED = 0;

const columns: readonly TableColumn<IndicatorRegistryEntry>[] = [
  {
    header: COPY.indicators.columns.indicator,
    render: (row) => (
      <>
        <Link to={indicatorPath(row.indicator_key)}>{row.label}</Link>
        <br />
        <span className="k">{row.indicator_key}</span>
      </>
    ),
  },
  { header: COPY_INDICATORS.columns.reads, render: (row) => row.description },
  {
    header: COPY.indicators.columns.active,
    align: 'key',
    render: (row) =>
      COPY_INDICATORS.versionWithParameters(
        row.active_config.version_number,
        formatParameterMap(row.active_config.parameters),
      ),
  },
  {
    header: COPY.indicators.columns.warmup,
    align: 'number',
    render: (row) => formatCount(row.active_config.warmup_bars),
  },
  {
    header: COPY_INDICATORS.columns.plotsOn,
    align: 'key',
    render: (row) => row.active_config.plot_axis,
  },
  {
    header: COPY_INDICATORS.columns.pinnedBy,
    align: 'number',
    render: (row) => formatCount(row.pinned_by_count),
  },
  {
    header: COPY_INDICATORS.columns.changed,
    align: 'key',
    render: (row) => formatMoment(row.changed_at),
  },
];

export const IndicatorsPage = () => {
  const indicators = useIndicators();

  return (
    <section className="screen">
      <ScreenHead title={COPY.indicators.title} lead={COPY.indicators.lead} />

      <AsyncSection<Page<IndicatorRegistryEntry>>
        isPending={indicators.isPending}
        error={indicators.error}
        data={indicators.data}
        isEmpty={(page) => page.items.length === NO_ITEMS}
        emptyMessage={COPY.indicators.empty}
        onRetry={() => void indicators.refetch()}
      >
        {(page) => {
          const stale = page.items.filter(
            (entry) => entry.pinned_by_count > NOTHING_PINNED,
          ).length;
          return (
            <>
              <Panel
                title={COPY_INDICATORS.registryTitle}
                subtitle={`${String(page.total)} · ${COPY_INDICATORS.registrySubtitle}`}
              >
                <DataTable
                  columns={columns}
                  rows={page.items}
                  rowKey={(row) => row.indicator_key}
                  caption={COPY_INDICATORS.registryCaption}
                />
              </Panel>
              {stale === NOTHING_PINNED ? null : (
                <p className="note warnnote">{COPY_INDICATORS.stalePins(stale)}</p>
              )}
            </>
          );
        }}
      </AsyncSection>
    </section>
  );
};
