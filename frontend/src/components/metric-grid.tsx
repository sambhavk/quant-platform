/**
 * A run's metrics beside the benchmark's, labelled by the claim they support
 * (S-12.9).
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
import { METRIC_DESCRIPTORS, formatMetric } from '@/constants/metrics';

interface MetricRow {
  key: string;
  label: string;
  strategy: string;
  benchmark: string;
}

const COLUMNS: readonly TableColumn<MetricRow>[] = [
  { header: COPY_RUNS.detail.metricColumn, render: (row) => row.label },
  { header: COPY.run.strategyColumn, align: 'number', render: (row) => row.strategy },
  { header: COPY.run.benchmarkColumn, align: 'number', render: (row) => row.benchmark },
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
    strategy: formatMetric(descriptor.key, metrics[descriptor.key]),
    benchmark: formatMetric(descriptor.key, benchmarkMetrics[descriptor.key]),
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
