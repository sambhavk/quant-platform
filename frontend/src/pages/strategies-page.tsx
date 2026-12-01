/**
 * Strategies (s-strategies, S-12.2, S-25.2 G-3).
 *
 * A strategy is a name and a ticker; everything that can change belongs to a
 * version. The table answers one question per row - can it run right now -
 * and every column comes back with the page rather than costing a request.
 */
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { NO_ITEMS } from '@/constants/config';
import { AsyncSection } from '@/components/async-section';
import { DataTable, type TableColumn } from '@/components/data-table';
import { PinStateChip } from '@/components/pin-state-chip';
import { RunnabilityChip } from '@/components/runnability-chip';
import { ScreenHead } from '@/components/screen-head';
import { COPY } from '@/constants/copy';
import { formatCount, formatMoment, formatRatio } from '@/constants/formats';
import { ROUTES, manualBuilderPath, mlBuilderPath } from '@/constants/routes';
import { useStrategies } from '@/hooks/use-strategies';
import type { Page, StrategyListRow } from '@/types/domain';

const KIND_ANY = '';
const KIND_MANUAL = 'manual';
const KIND_ML = 'ml';
const ARCHIVED_HIDDEN = 'hidden';
const ARCHIVED_SHOWN = 'shown';
const KIND_LABELS: Record<string, string> = { manual: 'manual', ml: 'ML model' };

const builderPathFor = (row: StrategyListRow): string =>
  row.kind === KIND_ML ? mlBuilderPath(row.id) : manualBuilderPath(row.id);

const columns: readonly TableColumn<StrategyListRow>[] = [
  {
    header: COPY.strategies.columns.name,
    render: (row) => <Link to={builderPathFor(row)}>{row.name}</Link>,
  },
  {
    header: COPY.strategies.columns.canRun,
    render: (row) => <RunnabilityChip runnability={row.runnability} />,
  },
  {
    header: COPY.strategies.columns.kind,
    render: (row) => <span className="chip">{KIND_LABELS[row.kind] ?? row.kind}</span>,
  },
  { header: 'Ticker', align: 'key', render: (row) => row.symbol ?? '—' },
  {
    header: COPY.strategies.columns.versions,
    align: 'number',
    render: (row) => formatCount(row.version_count),
  },
  {
    header: COPY.strategies.columns.latest,
    align: 'key',
    render: (row) =>
      row.latest_version_number === null || row.latest_version_number === undefined
        ? '—'
        : `v${String(row.latest_version_number)}${
            row.learner_key === null || row.learner_key === undefined
              ? ''
              : ` · ${row.learner_key}`
          }`,
  },
  {
    header: COPY.strategies.columns.indicators,
    render: (row) => <PinStateChip pinState={row.indicator_pin_state} />,
  },
  {
    header: COPY.strategies.columns.bestSharpe,
    align: 'number',
    render: (row) => formatRatio(row.best_sharpe),
  },
  {
    header: COPY.strategies.columns.runs,
    align: 'number',
    render: (row) => formatCount(row.run_count),
  },
  {
    header: COPY.strategies.columns.changed,
    align: 'key',
    render: (row) => formatMoment(row.changed_at),
  },
];

export const StrategiesPage = () => {
  const navigate = useNavigate();
  const [kind, setKind] = useState(KIND_ANY);
  const [archived, setArchived] = useState(ARCHIVED_HIDDEN);
  const strategies = useStrategies({
    kind: kind === KIND_ANY ? undefined : kind,
    includeArchived: archived === ARCHIVED_SHOWN,
  });

  return (
    <section className="screen">
      <ScreenHead
        title={COPY.strategies.title}
        lead={COPY.strategies.lead}
        actions={
          <>
            <button
              type="button"
              className="btn"
              onClick={() => void navigate(ROUTES.newManual)}
            >
              {COPY.strategies.newManual}
            </button>
            <button
              type="button"
              className="btn primary"
              onClick={() => void navigate(ROUTES.newMl)}
            >
              {COPY.strategies.newMl}
            </button>
          </>
        }
      />

      <div className="bar">
        <div className="field">
          <label htmlFor="strategy-kind">{COPY.strategies.columns.kind}</label>
          <select
            id="strategy-kind"
            value={kind}
            onChange={(event) => {
              setKind(event.target.value);
            }}
          >
            <option value={KIND_ANY}>Any</option>
            <option value={KIND_MANUAL}>{KIND_LABELS[KIND_MANUAL]}</option>
            <option value={KIND_ML}>{KIND_LABELS[KIND_ML]}</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="strategy-archived">Archived</label>
          <select
            id="strategy-archived"
            value={archived}
            onChange={(event) => {
              setArchived(event.target.value);
            }}
          >
            <option value={ARCHIVED_HIDDEN}>Hidden</option>
            <option value={ARCHIVED_SHOWN}>Shown</option>
          </select>
        </div>
      </div>

      <AsyncSection<Page<StrategyListRow>>
        isPending={strategies.isPending}
        error={strategies.error}
        data={strategies.data}
        isEmpty={(page) => page.items.length === NO_ITEMS}
        emptyMessage={COPY.strategies.empty}
        emptyAction={
          <button
            type="button"
            className="btn primary"
            onClick={() => void navigate(ROUTES.newManual)}
          >
            {COPY.strategies.newManual}
          </button>
        }
        onRetry={() => void strategies.refetch()}
      >
        {(page) => (
          <div className="panel">
            <DataTable
              columns={columns}
              rows={page.items}
              rowKey={(row) => String(row.id)}
              caption={COPY.strategies.lead}
            />
          </div>
        )}
      </AsyncSection>
    </section>
  );
};
