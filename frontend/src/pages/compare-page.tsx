/**
 * Compare runs (s-compare, S-12.8).
 *
 * Two to four runs on one pane and one metric column each. Every curve starts
 * at 100 on its own first session, because the runs cover different ranges and
 * two of them may be on different tickers: that is the screen's whole reason,
 * so it is the lead sentence rather than a footnote.
 *
 * The run ids come from the URL, which is what the Runs screen links to, and
 * the alignment and scaling controls send nothing while they sit on the
 * defaults the backend already applies.
 */
import { useState, type ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { DataTable, type TableColumn } from '@/components/data-table';
import { EmptyState } from '@/components/empty-state';
import { LineChart } from '@/components/line-chart';
import { Panel } from '@/components/panel';
import { PlotLegend } from '@/components/plot-legend';
import { ScreenHead } from '@/components/screen-head';
import {
  ALIGN_DATE,
  ALIGN_SESSION_ORDINAL,
  BENCHMARK_HIDDEN,
  BENCHMARK_SHOWN,
  DEFAULT_ALIGN,
  DEFAULT_BENCHMARK_VISIBILITY,
  DEFAULT_NORMALIZE,
  NORMALIZE_INDEX_100,
  NORMALIZE_NONE,
  asBenchmarkVisibility,
  asComparisonAlign,
  asComparisonNormalize,
  type BenchmarkVisibility,
  type ComparisonAlign,
  type ComparisonNormalize,
} from '@/constants/comparison';
import { MAX_COMPARISON_RUNS, MIN_COMPARISON_RUNS, NO_ITEMS } from '@/constants/config';
import { COPY } from '@/constants/copy';
import { formatMoney, formatRatio } from '@/constants/formats';
import { EXTRA_COPY } from '@/constants/copy-system';
import { ROUTES, RUN_IDS_PARAM } from '@/constants/routes';
import { useRunComparison } from '@/hooks/use-run-comparison';
import {
  COMPARISON_ROWS,
  axisOf,
  bestMetricOf,
  chartAriaLabel,
  isSampleClaimShared,
  metricOf,
  runLabel,
  seriesOf,
  type ComparisonRow,
} from '@/hooks/use-run-comparison-view';
import type { RunComparison, RunSummary } from '@/types/domain';

const FIRST_RUN_ID = 1;

/**
 * The run ids the URL carries: whole, positive, and each one once. An id of
 * zero or a repeated id would count towards the two-to-four limit without
 * naming a second run to compare.
 */
const runIdsFrom = (values: readonly string[]): readonly number[] => [
  ...new Set(
    values
      .map((value) => Number(value))
      .filter((value) => Number.isInteger(value) && value >= FIRST_RUN_ID),
  ),
];

const cellOf = (
  row: ComparisonRow,
  run: RunSummary,
  runs: readonly RunSummary[],
  isBestMarked: boolean,
): ReactNode => {
  if (!row.isMetric) return row.render(run);
  const value = metricOf(run, row.metricKey);
  const text = row.render(value);
  if (!isBestMarked) return text;
  const best = bestMetricOf(runs, row.metricKey, row.isHigherBetter);
  if (value === undefined || best === undefined || value !== best) return text;
  return (
    <strong>
      {text}
      <span className="visually-hidden"> {EXTRA_COPY.compare.bestInRow}</span>
    </strong>
  );
};

const columnsOf = (
  runs: readonly RunSummary[],
  isBestMarked: boolean,
): readonly TableColumn<ComparisonRow>[] => [
  { header: EXTRA_COPY.compare.metricColumn, render: (row) => row.label },
  ...runs.map((run) => ({
    header: runLabel(run),
    align: 'number' as const,
    render: (row: ComparisonRow) => cellOf(row, run, runs, isBestMarked),
  })),
];

export const ComparePage = () => {
  const [params] = useSearchParams();
  const [align, setAlign] = useState<ComparisonAlign | null>(null);
  const [normalize, setNormalize] = useState<ComparisonNormalize | null>(null);
  const [benchmark, setBenchmark] = useState<BenchmarkVisibility>(DEFAULT_BENCHMARK_VISIBILITY);

  const runIds = runIdsFrom(params.getAll(RUN_IDS_PARAM));
  const isCountAllowed =
    runIds.length >= MIN_COMPARISON_RUNS && runIds.length <= MAX_COMPARISON_RUNS;
  const comparison = useRunComparison(
    { runIds, align: align ?? undefined, normalize: normalize ?? undefined },
    isCountAllowed,
  );
  const isIndexed = (normalize ?? DEFAULT_NORMALIZE) === NORMALIZE_INDEX_100;
  const isOrdinal = (align ?? DEFAULT_ALIGN) === ALIGN_SESSION_ORDINAL;

  return (
    <section className="screen">
      <ScreenHead
        title={COPY.compare.title}
        lead={COPY.compare.lead}
        actions={
          <Link className="btn" to={ROUTES.runs}>
            {EXTRA_COPY.compare.addRun}
          </Link>
        }
      />

      <div className="bar">
        <div className="field">
          <label htmlFor="compare-align">{COPY.compare.alignLabel}</label>
          <select
            id="compare-align"
            value={align ?? DEFAULT_ALIGN}
            onChange={(event) => {
              setAlign(asComparisonAlign(event.target.value));
            }}
          >
            <option value={ALIGN_SESSION_ORDINAL}>{COPY.compare.alignOrdinal}</option>
            <option value={ALIGN_DATE}>{COPY.compare.alignDate}</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="compare-benchmark">{EXTRA_COPY.compare.benchmarkLabelControl}</label>
          <select
            id="compare-benchmark"
            value={benchmark}
            onChange={(event) => {
              setBenchmark(asBenchmarkVisibility(event.target.value));
            }}
          >
            <option value={BENCHMARK_SHOWN}>{EXTRA_COPY.compare.benchmarkShown}</option>
            <option value={BENCHMARK_HIDDEN}>{EXTRA_COPY.compare.benchmarkHidden}</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="compare-normalize">{COPY.compare.normalizeLabel}</label>
          <select
            id="compare-normalize"
            value={normalize ?? DEFAULT_NORMALIZE}
            onChange={(event) => {
              setNormalize(asComparisonNormalize(event.target.value));
            }}
          >
            <option value={NORMALIZE_INDEX_100}>{COPY.compare.normalizeIndex}</option>
            <option value={NORMALIZE_NONE}>{COPY.compare.normalizeNone}</option>
          </select>
        </div>
      </div>

      {runIds.length > MAX_COMPARISON_RUNS ? (
        <p className="note sealnote" role="alert">
          {COPY.compare.tooMany}
        </p>
      ) : null}

      {isCountAllowed ? (
        <AsyncSection<RunComparison>
          isPending={comparison.isPending}
          error={comparison.error}
          data={comparison.data}
          isEmpty={(data) => data.runs.length === NO_ITEMS}
          emptyMessage={COPY.compare.empty}
          onRetry={() => void comparison.refetch()}
        >
          {(data) => {
            const series = seriesOf(data, benchmark === BENCHMARK_SHOWN);
            const isBestMarked = isSampleClaimShared(data.runs);
            return (
              <>
                <Panel
                  title={
                    isIndexed
                      ? EXTRA_COPY.compare.chartTitleIndexed
                      : EXTRA_COPY.compare.chartTitleAsTraded
                  }
                  subtitle={
                    isOrdinal
                      ? EXTRA_COPY.compare.chartSubtitleOrdinal
                      : EXTRA_COPY.compare.chartSubtitleDate
                  }
                >
                  <div className="body">
                    <LineChart
                      dates={axisOf(data)}
                      series={series}
                      leftAxisLabel={EXTRA_COPY.compare.valueAxis}
                      ariaLabel={chartAriaLabel(series, isIndexed)}
                      formatLeftValue={isIndexed ? formatRatio : formatMoney}
                    />
                    <PlotLegend series={series} />
                  </div>
                </Panel>

                <Panel
                  title={EXTRA_COPY.compare.tableTitle}
                  subtitle={
                    isBestMarked
                      ? EXTRA_COPY.compare.tableSubtitle
                      : EXTRA_COPY.compare.tableSubtitleMixedSample
                  }
                >
                  <DataTable
                    columns={columnsOf(data.runs, isBestMarked)}
                    rows={COMPARISON_ROWS}
                    rowKey={(row) => row.label}
                    caption={EXTRA_COPY.compare.caption}
                  />
                </Panel>
              </>
            );
          }}
        </AsyncSection>
      ) : (
        <EmptyState
          message={COPY.compare.empty}
          action={
            <Link className="btn primary" to={ROUTES.runs}>
              {EXTRA_COPY.compare.addRun}
            </Link>
          }
        />
      )}
    </section>
  );
};
