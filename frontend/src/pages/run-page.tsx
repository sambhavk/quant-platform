/**
 * Run detail.
 *
 * Four tabs, because a run answers four separate questions: what it scored,
 * how it got there, what it traded, and what it was run with. The metrics tab
 * says in so many words whether its figures are in-sample or out-of-sample,
 * because a validation Sharpe read as a test Sharpe is the one mistake this
 * screen exists to prevent.
 *
 * Configuration prints what was frozen at submit time. A run written before
 * that column existed has no frozen record, and says so rather than printing
 * zeroes for a round lot and an execution delay nobody recorded.
 */
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { BarQualityNote } from '@/components/bar-quality-note';
import { ErrorState } from '@/components/error-state';
import { ExportMenu } from '@/components/export-menu';
import { JobProgress } from '@/components/job-progress';
import { LineChart } from '@/components/line-chart';
import { PaginationBar } from '@/components/pagination-bar';
import { PlotLegend } from '@/components/plot-legend';
import { MetricGrid } from '@/components/metric-grid';
import {
  METRIC_DESCRIPTORS,
  METRIC_SERIES,
  type MetricCell,
  metricCellOf,
} from '@/constants/metrics';
import { Panel } from '@/components/panel';
import { ScreenHead } from '@/components/screen-head';
import { TabPane } from '@/components/tab-pane';
import { TabStrip, type TabDefinition } from '@/components/tab-strip';
import { FIRST_PAGE_OFFSET, NO_ITEMS } from '@/constants/config';
import { COPY } from '@/constants/copy';
import { COPY_RUNS, TRADE_SIDE } from '@/constants/copy-runs';
import { MISSING_VALUE, formatCount, formatMoney, formatRatio } from '@/constants/formats';
import { formatWireDecimal } from '@/constants/wire-decimals';
import { ROUTES } from '@/constants/routes';
import {
  sampleLabelFor,
  useResubmitRun,
  useRunDetail,
  useRunEquityCurve,
  useRunTrades,
} from '@/hooks/use-run-detail';
import {
  configurationRows,
  equitySeriesOf,
  impactOf,
  leadOf,
  signClassOf,
  tradePageTotals,
} from '@/hooks/use-run-detail-view';
import type { EquityCurve, Page, RunDetail, TradeRow } from '@/types/domain';

const TAB_ID = {
  metrics: 'run-metrics',
  equity: 'run-equity',
  trades: 'run-trades',
  configuration: 'run-configuration',
} as const;

/**
 * A headline figure, or a dash that carries the reason there is none.
 *
 * The reason comes from `metricCellOf`, the same seam the metric grid reads,
 * so the headline and the grid below it never explain one absence two ways -
 * and a run stored before a metric existed is never written as a zero.
 */
const HeadlineFigure = ({ cell }: { cell: MetricCell }) =>
  cell.absenceNote === null ? (
    <>{cell.text}</>
  ) : (
    <span title={cell.absenceNote} aria-label={cell.absenceNote}>
      {cell.text}
    </span>
  );

interface RunDetailBodyProps {
  run: RunDetail;
}

/**
 * One run's screen, below the read that found it.
 *
 * A component of its own because the tab, the trade page and the job being
 * watched are this run's state, not the route's: react-router keeps the page
 * component mounted when `:runId` changes, so a body left in it would show
 * run A's job progress and A's trade offset against run B. Mounted under the
 * run's id, it is a new component for a new run and starts from the top.
 */
const RunDetailBody = ({ run }: RunDetailBodyProps) => {
  const [activeId, setActiveId] = useState<string>(TAB_ID.metrics);
  const [tradeOffset, setTradeOffset] = useState(FIRST_PAGE_OFFSET);
  const [jobId, setJobId] = useState<number | null>(null);
  const curve = useRunEquityCurve(run.id, activeId === TAB_ID.equity);
  const trades = useRunTrades(run.id, tradeOffset, activeId === TAB_ID.trades);
  const resubmit = useResubmitRun();
  const sampleLabel = sampleLabelFor(run.period, run.strategy_kind);

  const tabs: readonly TabDefinition[] = [
    { id: TAB_ID.metrics, label: COPY.run.metrics },
    { id: TAB_ID.equity, label: COPY.run.equity },
    { id: TAB_ID.trades, label: COPY.run.trades, badge: String(run.trade_count) },
    { id: TAB_ID.configuration, label: COPY.run.configuration },
  ];

  return (
    <>
      <ScreenHead
        title={COPY_RUNS.detail.title(run.id)}
        lead={leadOf(run)}
        actions={
          <>
            <ExportMenu runId={run.id} />
            <button
              type="button"
              className="btn primary"
              title={COPY_RUNS.detail.reRunHint}
              disabled={resubmit.isPending}
              onClick={() => {
                resubmit.mutate(run, {
                  onSuccess: (job) => {
                    setJobId(job.job_id);
                  },
                });
              }}
            >
              {COPY_RUNS.detail.reRun}
            </button>
          </>
        }
      />

      {resubmit.error === null ? null : <ErrorState error={resubmit.error} />}

      <Panel
        title={COPY_RUNS.detail.headlineTitle(sampleLabel)}
        subtitle={
          sampleLabel === null
            ? COPY_RUNS.detail.unfittedNote
            : COPY_RUNS.detail.sampleNote(sampleLabel)
        }
      >
        <div className="body">
          <dl className="readout">
            {METRIC_DESCRIPTORS.map((descriptor) => (
              <div key={descriptor.key}>
                <dt>{descriptor.label}</dt>
                <dd className={signClassOf(descriptor.key, run.metrics[descriptor.key])}>
                  <HeadlineFigure
                    cell={metricCellOf(
                      descriptor.key,
                      run.metrics[descriptor.key],
                      METRIC_SERIES.strategy,
                    )}
                  />
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </Panel>

      {jobId === null ? null : <JobProgress jobId={jobId} />}

      <TabStrip
        tabs={tabs}
        activeId={activeId}
        onSelect={setActiveId}
        label={COPY_RUNS.detail.tabsLabel}
      />

      <TabPane tabId={TAB_ID.metrics} activeId={activeId}>
        <Panel
          title={COPY_RUNS.detail.metricsTitle}
          subtitle={COPY_RUNS.detail.metricsSubtitle}
        >
          <div className="body stack">
            <MetricGrid
              metrics={run.metrics}
              benchmarkMetrics={run.benchmark_metrics}
              sampleLabel={sampleLabel}
            />
          </div>
        </Panel>

        <Panel
          title={COPY_RUNS.detail.barQualityTitle}
          subtitle={COPY_RUNS.detail.barQualitySubtitle}
        >
          <div className="body stack">
            <BarQualityNote quality={run.bar_quality} />
          </div>
        </Panel>
      </TabPane>

      <TabPane tabId={TAB_ID.equity} activeId={activeId}>
        <AsyncSection<EquityCurve>
          isPending={curve.isPending}
          error={curve.error}
          data={curve.data}
          isEmpty={(data) => data.dates.length === NO_ITEMS}
          emptyMessage={COPY_RUNS.detail.equityEmpty}
          onRetry={() => void curve.refetch()}
        >
          {(data) => (
            <Panel
              title={COPY_RUNS.detail.equityTitle}
              subtitle={COPY_RUNS.detail.equitySubtitle}
            >
              <div className="body">
                <LineChart
                  dates={data.dates}
                  series={equitySeriesOf(data)}
                  leftAxisLabel={COPY_RUNS.detail.valueAxis}
                  rightAxisLabel={COPY_RUNS.detail.drawdownAxis}
                  ariaLabel={COPY_RUNS.detail.equityAriaLabel(
                    data.dates[0] ?? MISSING_VALUE,
                    data.dates[data.dates.length - 1] ?? MISSING_VALUE,
                  )}
                  formatLeftValue={formatMoney}
                  formatRightValue={formatRatio}
                />
                <PlotLegend series={equitySeriesOf(data)} />
                <p className="hint">
                  <Link to={ROUTES.compare}>{COPY_RUNS.detail.addToCompare}</Link>
                </p>
              </div>
            </Panel>
          )}
        </AsyncSection>
      </TabPane>

      <TabPane tabId={TAB_ID.trades} activeId={activeId}>
        <AsyncSection<Page<TradeRow>>
          isPending={trades.isPending}
          error={trades.error}
          data={trades.data}
          isEmpty={(page) => page.items.length === NO_ITEMS}
          emptyMessage={COPY_RUNS.detail.tradesEmpty}
          onRetry={() => void trades.refetch()}
        >
          {(page) => (
            <Panel
              title={COPY_RUNS.detail.tradesTitle}
              subtitle={COPY_RUNS.detail.tradesSubtitle(
                page.total,
                run.simulation_config?.execution_delay_sessions ?? null,
              )}
            >
              <div className="scroll">
                <table>
                  <caption>{COPY_RUNS.detail.tradesCaption}</caption>
                  <thead>
                    <tr>
                      <th>{COPY_RUNS.detail.tradeColumns.session}</th>
                      <th>{COPY_RUNS.detail.tradeColumns.side}</th>
                      <th className="n">{COPY_RUNS.detail.tradeColumns.shares}</th>
                      <th className="n">{COPY_RUNS.detail.tradeColumns.price}</th>
                      <th className="n">{COPY_RUNS.detail.tradeColumns.cost}</th>
                      <th className="n">{COPY_RUNS.detail.tradeColumns.impact}</th>
                      <th className="n">{COPY_RUNS.detail.tradeColumns.cashAfter}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {page.items.map((trade) => (
                      <tr key={trade.id}>
                        <td className="k">{trade.trade_date}</td>
                        <td>
                          <span
                            className={trade.side === TRADE_SIDE.buy ? 'chip ok' : 'chip bad'}
                          >
                            {trade.side}
                          </span>
                        </td>
                        <td className="n">{formatCount(trade.shares)}</td>
                        <td className="n">{formatWireDecimal(trade.price)}</td>
                        <td className="n">{formatWireDecimal(trade.cost_total)}</td>
                        <td className="n">{formatWireDecimal(impactOf(trade))}</td>
                        <td className="n">{formatWireDecimal(trade.cash_after)}</td>
                      </tr>
                    ))}
                    <tr className="sum">
                      <td>{COPY_RUNS.detail.pageTotalsRow}</td>
                      <td />
                      <td className="n">{MISSING_VALUE}</td>
                      <td className="n">{MISSING_VALUE}</td>
                      <td className="n">{tradePageTotals(page.items).cost}</td>
                      <td className="n">{tradePageTotals(page.items).impact}</td>
                      <td className="n">{MISSING_VALUE}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <PaginationBar
                offset={tradeOffset}
                shown={page.items.length}
                total={page.total}
                onOffsetChange={setTradeOffset}
                label={COPY_RUNS.detail.pageLabel}
              />
              <p className="body hint">
                {COPY_RUNS.detail.runTotalCost(formatWireDecimal(run.total_cost))}
              </p>
            </Panel>
          )}
        </AsyncSection>
      </TabPane>

      <TabPane tabId={TAB_ID.configuration} activeId={activeId}>
        <Panel title={COPY_RUNS.detail.configTitle} subtitle={COPY.run.frozenAtSubmit}>
          <div className="scroll">
            <table>
              <tbody>
                {configurationRows(run, run.simulation_config ?? null).map((row) => (
                  <tr key={row.label}>
                    <td>{row.label}</td>
                    <td className="k">{row.value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {run.simulation_config === null || run.simulation_config === undefined ? (
            <div className="body">
              <p className="note">{COPY_RUNS.detail.noSimulationConfig}</p>
            </div>
          ) : null}
        </Panel>
      </TabPane>
    </>
  );
};

export const RunPage = () => {
  const { runId: runIdParam } = useParams();
  const runId = Number(runIdParam);
  const run = useRunDetail(runId);

  return (
    <section className="screen">
      <p className="crumb">{COPY_RUNS.detail.crumb(runId)}</p>

      <AsyncSection<RunDetail>
        isPending={run.isPending}
        error={run.error}
        data={run.data}
        emptyMessage={COPY_RUNS.detail.notFound}
        onRetry={() => void run.refetch()}
      >
        {(detail) => <RunDetailBody key={detail.id} run={detail} />}
      </AsyncSection>
    </section>
  );
};
