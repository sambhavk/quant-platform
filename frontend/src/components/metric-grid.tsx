/**
 * A run's metrics beside the benchmark's, labelled by the claim they support.
 *
 * The label is mandatory copy, not decoration: a validation figure and a test
 * figure are different claims, and a grid that printed neither word would let
 * the first read as the second. A manual run is fitted on nothing, so it says
 * that instead of borrowing either word.
 *
 * How a metric reads is in `constants/metrics.ts`, because the Runs list and
 * Compare write the same figures and must write them the same way.
 */
import { DataTable, type TableColumn } from '@/components/data-table';
import { COPY } from '@/constants/copy';
import { COPY_RUNS } from '@/constants/copy-runs';
import {
  METRIC_DESCRIPTORS,
  METRIC_SERIES,
  type MetricCell,
  metricCellOf,
} from '@/constants/metrics';

interface MetricRow {
  key: string;
  label: string;
  strategy: MetricCell;
  benchmark: MetricCell;
}

/**
 * A figure, or a dash that carries its own explanation. The reason rides on
 * the cell rather than a footnote because the two absences differ per cell:
 * the benchmark cannot have a turnover at all, while a run stored before the
 * metric existed simply has none.
 */
const Figure = ({ cell }: { cell: MetricCell }) =>
  cell.absenceNote === null ? (
    <>{cell.text}</>
  ) : (
    <span title={cell.absenceNote} aria-label={cell.absenceNote}>
      {cell.text}
    </span>
  );

const COLUMNS: readonly TableColumn<MetricRow>[] = [
  { header: COPY_RUNS.detail.metricColumn, render: (row) => row.label },
  {
    header: COPY.run.strategyColumn,
    align: 'number',
    render: (row) => <Figure cell={row.strategy} />,
  },
  {
    header: COPY.run.benchmarkColumn,
    align: 'number',
    render: (row) => <Figure cell={row.benchmark} />,
  },
];

interface MetricGridProps {
  metrics: Record<string, number>;
  benchmarkMetrics: Record<string, number>;
  /** `in-sample`, `out-of-sample`, or null when nothing was fitted. */
  sampleLabel: string | null;
}

export const MetricGrid = ({ metrics, benchmarkMetrics, sampleLabel }: MetricGridProps) => {
  const rows: readonly MetricRow[] = METRIC_DESCRIPTORS.map((descriptor) => ({
    key: descriptor.key,
    label: descriptor.label,
    strategy: metricCellOf(descriptor.key, metrics[descriptor.key], METRIC_SERIES.strategy),
    benchmark: metricCellOf(
      descriptor.key,
      benchmarkMetrics[descriptor.key],
      METRIC_SERIES.benchmark,
    ),
  }));

  return (
    <>
      <p className="note">
        {sampleLabel === null
          ? COPY_RUNS.detail.unfittedNote
          : COPY_RUNS.detail.sampleNote(sampleLabel)}
      </p>
      <DataTable
        columns={COLUMNS}
        rows={rows}
        rowKey={(row) => row.key}
        caption={COPY_RUNS.detail.metricsCaption}
      />
    </>
  );
};
