/**
 * Runs (s-runs, S-12.6, S-12.8, S-25.2 G-3).
 *
 * One row per period a run covered, because a Sharpe on an ML test window is
 * not the same claim as one on a manual full range - so the range a row
 * covered is a column rather than a footnote. Every row arrives with its
 * strategy's name, kind, version and ticker, so the list never resolves a
 * version id itself.
 *
 * The table is written here rather than through `DataTable`, because this one
 * needs three things that component does not have: a sortable header, a
 * per-row selection box, and the selected-row wash the design uses.
 */
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { ErrorState } from '@/components/error-state';
import { formatMetric } from '@/constants/metrics';
import { PaginationBar } from '@/components/pagination-bar';
import { ScreenHead } from '@/components/screen-head';
import { FIRST_PAGE_OFFSET, MAX_COMPARISON_RUNS, NO_ITEMS } from '@/constants/config';
import { COPY } from '@/constants/copy';
import { COPY_RUNS, METRIC_KEY, RUN_ORDER_KEY, RUN_PERIOD } from '@/constants/copy-runs';
import { MISSING_VALUE, formatMoment, formatRange } from '@/constants/formats';
import { ROUTES, RUN_IDS_PARAM, runPath } from '@/constants/routes';
import { EMPTY_RUN_FILTERS, useRunSelection, useRuns, type RunFilters } from '@/hooks/use-runs';
import { useStrategies } from '@/hooks/use-strategies';
import type { Page, RunSummary } from '@/types/domain';

const MINIMUM_COMPARISON_RUNS = 2;

const SORTABLE_COLUMNS: readonly string[] = [
  METRIC_KEY.sharpeRatio,
  METRIC_KEY.cumulativeReturn,
  METRIC_KEY.averageDailyReturn,
  METRIC_KEY.stdDailyReturn,
  METRIC_KEY.maximumDrawdown,
  METRIC_KEY.finalValue,
];

const PERIOD_BAND_CLASS: Record<string, string> = {
  [RUN_PERIOD.training]: 'b-train',
  [RUN_PERIOD.validation]: 'b-valid',
  [RUN_PERIOD.test]: 'b-test',
};

/**
 * A period this build does not know gets the neutral hatch rather than the
 * training colour: painting it as training would state which window the run
 * covered, which is the one thing this badge must not get wrong.
 */
const UNKNOWN_PERIOD_BAND_CLASS = 'b-purge';

const SORT_OPTIONS: readonly string[] = [...SORTABLE_COLUMNS, RUN_ORDER_KEY.createdAt];

const periodLabelOf = (period: string): string => COPY_RUNS.periodLabel[period] ?? period;

const strategyLabelOf = (row: RunSummary): string =>
  COPY_RUNS.versionedName(row.strategy_name, row.version_number);

const comparePathFor = (runIds: readonly number[]): string => {
  const params = new URLSearchParams();
  runIds.forEach((runId) => {
    params.append(RUN_IDS_PARAM, String(runId));
  });
  return `${ROUTES.compare}?${params.toString()}`;
};

/**
 * The range badge: one band, coloured for the window the row covered, with
 * the window's name beside it so colour is never the only signal (S-12).
 */
const rangeBadge = (row: RunSummary) => {
  const label = periodLabelOf(row.period);
  const range = formatRange(row.start_date, row.end_date);
  return (
    <span className="inline-row">
      <span className="mini" title={`${label}, ${range}`} aria-hidden="true">
        <i className={PERIOD_BAND_CLASS[row.period] ?? UNKNOWN_PERIOD_BAND_CLASS} />
      </span>
      <span>{label}</span>
    </span>
  );
};

export const RunsPage = () => {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<RunFilters>(EMPTY_RUN_FILTERS);
  const [offset, setOffset] = useState(FIRST_PAGE_OFFSET);
  const runs = useRuns(filters, offset);
  /** The strategies themselves, not the strategies on this page of runs: a
   * strategy whose runs all sit on a later page must still be pickable, and
   * the Strategies list is already read and cached elsewhere. */
  const strategies = useStrategies();
  const selection = useRunSelection();

  const change = (next: Partial<RunFilters>) => {
    setFilters((current) => ({ ...current, ...next }));
    setOffset(FIRST_PAGE_OFFSET);
  };

  const canCompare = selection.selectedIds.length >= MINIMUM_COMPARISON_RUNS;

  return (
    <section className="screen">
      <ScreenHead
        title={COPY.runs.title}
        lead={COPY.runs.lead}
        actions={
          <>
            <button
              type="button"
              className="btn"
              title={COPY_RUNS.list.newRunHint}
              onClick={() => void navigate(ROUTES.strategies)}
            >
              {COPY.runs.newRun}
            </button>
            <button
              type="button"
              className="btn primary"
              disabled={!canCompare}
              title={canCompare ? undefined : COPY_RUNS.list.compareTooFew}
              onClick={() => void navigate(comparePathFor(selection.selectedIds))}
            >
              {COPY.runs.compareSelected}
            </button>
          </>
        }
      />

      <div className="bar">
        <div className="field grow">
          <label htmlFor="runs-strategy">{COPY_RUNS.list.strategyFilterLabel}</label>
          <select
            id="runs-strategy"
            disabled={strategies.isPending}
            value={filters.strategyId === null ? '' : String(filters.strategyId)}
            onChange={(event) => {
              change({
                strategyId: event.target.value === '' ? null : Number(event.target.value),
              });
            }}
          >
            <option value="">{COPY_RUNS.list.allStrategies}</option>
            {(strategies.data?.items ?? []).map((strategy) => (
              <option key={strategy.id} value={String(strategy.id)}>
                {strategy.name}
              </option>
            ))}
          </select>
          {strategies.error === null ? null : (
            <ErrorState error={strategies.error} onRetry={() => void strategies.refetch()} />
          )}
        </div>
        <div className="field">
          <label htmlFor="runs-period">{COPY_RUNS.list.periodFilterLabel}</label>
          <select
            id="runs-period"
            value={filters.period ?? ''}
            onChange={(event) => {
              change({ period: event.target.value === '' ? null : event.target.value });
            }}
          >
            <option value="">{COPY_RUNS.list.anyPeriod}</option>
            {Object.values(RUN_PERIOD).map((period) => (
              <option key={period} value={period}>
                {periodLabelOf(period)}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="runs-sort">{COPY_RUNS.list.sortLabel}</label>
          <select
            id="runs-sort"
            value={filters.orderBy}
            onChange={(event) => {
              change({ orderBy: event.target.value });
            }}
          >
            {SORT_OPTIONS.map((key) => (
              <option key={key} value={key}>
                {COPY_RUNS.list.sortedHint(COPY_RUNS.orderLabel[key] ?? key)}
              </option>
            ))}
          </select>
        </div>
      </div>
      <p className="hint spaced">
        {`${COPY_RUNS.list.compareHint(selection.selectedIds.length, MAX_COMPARISON_RUNS)} ${
          selection.canSelectMore ? '' : COPY_RUNS.list.compareTooMany(MAX_COMPARISON_RUNS)
        }`.trim()}
      </p>

      <AsyncSection<Page<RunSummary>>
        isPending={runs.isPending}
        error={runs.error}
        data={runs.data}
        isEmpty={(page) => page.items.length === NO_ITEMS}
        emptyMessage={COPY.runs.empty}
        onRetry={() => void runs.refetch()}
      >
        {(page) => (
          <div className="panel">
            <header>
              <h2>{COPY.runs.title}</h2>
              <p>{COPY_RUNS.list.countLabel(page.total)}</p>
            </header>
            <div className="scroll">
              <table>
                <caption>{COPY_RUNS.list.caption}</caption>
                <thead>
                  <tr>
                    <th>
                      <button
                        type="button"
                        className="btn quiet"
                        disabled={selection.selectedIds.length === NO_ITEMS}
                        aria-label={COPY_RUNS.list.clearSelectionLabel(
                          selection.selectedIds.length,
                        )}
                        onClick={selection.clear}
                      >
                        {COPY_RUNS.list.clearSelection}
                      </button>
                    </th>
                    <th>{COPY_RUNS.list.runColumn}</th>
                    <th>{COPY.runs.columns.strategy}</th>
                    <th>{COPY.runs.columns.kind}</th>
                    <th>{COPY.runs.columns.range}</th>
                    {SORTABLE_COLUMNS.map((key) => (
                      <th
                        key={key}
                        className={filters.orderBy === key ? 'n sorted' : 'n'}
                        aria-sort={filters.orderBy === key ? 'descending' : 'none'}
                      >
                        <button
                          type="button"
                          onClick={() => {
                            change({ orderBy: key });
                          }}
                        >
                          {COPY_RUNS.orderLabel[key] ?? key}
                        </button>
                      </th>
                    ))}
                    <th>{COPY.runs.columns.created}</th>
                  </tr>
                </thead>
                <tbody>
                  {page.items.map((row) => {
                    const isSelected = selection.isSelected(row.id);
                    return (
                      <tr key={row.id} className={isSelected ? 'sel' : undefined}>
                        <td>
                          <input
                            type="checkbox"
                            aria-label={COPY_RUNS.list.selectRowLabel(row.id)}
                            className="auto-width"
                            checked={isSelected}
                            disabled={!isSelected && !selection.canSelectMore}
                            title={
                              isSelected || selection.canSelectMore
                                ? undefined
                                : COPY_RUNS.list.compareTooMany(MAX_COMPARISON_RUNS)
                            }
                            onChange={() => {
                              selection.toggle(row.id);
                            }}
                          />
                        </td>
                        <td className="k">
                          <Link to={runPath(row.id)}>{`#${String(row.id)}`}</Link>
                        </td>
                        <td>{`${strategyLabelOf(row)}${
                          row.symbol === null || row.symbol === undefined
                            ? ''
                            : `, ${row.symbol}`
                        }`}</td>
                        <td>
                          <span className="chip">{row.strategy_kind ?? MISSING_VALUE}</span>
                        </td>
                        <td>{rangeBadge(row)}</td>
                        {SORTABLE_COLUMNS.map((key) => (
                          <td key={key} className="n">
                            {formatMetric(key, row.metrics[key])}
                          </td>
                        ))}
                        <td className="k">{formatMoment(row.created_at)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <PaginationBar
              offset={offset}
              shown={page.items.length}
              total={page.total}
              onOffsetChange={setOffset}
              label={COPY_RUNS.list.pageLabel}
            />
          </div>
        )}
      </AsyncSection>

      <p className="note">{COPY_RUNS.list.unsortableNote}</p>
    </section>
  );
};
