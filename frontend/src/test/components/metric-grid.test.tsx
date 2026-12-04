/**
 * B5: the three metrics added after runs 1-12 were stored must read as absent,
 * never as zero.
 *
 * A run with no stored exposure did not spend 0% of its sessions in the
 * market, and a benchmark with no turnover did not turn its equity over 0.00
 * times - buy and hold has no turnover to report. Both are a dash, and the
 * dash carries which of the two it is, because a reader shown "no data" on
 * the benchmark column would go looking for a server bug that is not there.
 */
import { describe, expect, it } from 'vitest';
import { screen, within } from '@testing-library/react';
import { renderScreen } from '@/test/render-screen';
import { MetricGrid } from '@/components/metric-grid';
import { COPY_RUNS, METRIC_KEY } from '@/constants/copy-runs';
import { MISSING_VALUE } from '@/constants/formats';

const SAMPLE_LABEL = 'out-of-sample';

const rowCellsOf = (label: string): readonly (string | null)[] => {
  const row = screen
    .getAllByRole('row')
    .find((candidate) => within(candidate).queryAllByRole('cell')[0]?.textContent === label);
  if (row === undefined) throw new Error(`No row for ${label}`);
  return within(row)
    .getAllByRole('cell')
    .map((cell) => cell.textContent);
};

describe('MetricGrid', () => {
  it('writes the three new metrics in their own units', () => {
    renderScreen(
      <MetricGrid
        metrics={{
          [METRIC_KEY.exposure]: 0.112,
          [METRIC_KEY.turnover]: 2,
          [METRIC_KEY.hitRate]: 0.4,
        }}
        benchmarkMetrics={{}}
        sampleLabel={SAMPLE_LABEL}
      />,
    );

    expect(rowCellsOf(COPY_RUNS.metricLabel[METRIC_KEY.exposure] ?? '')).toContain('11.20%');
    expect(rowCellsOf(COPY_RUNS.metricLabel[METRIC_KEY.turnover] ?? '')).toContain('2.00x');
    expect(rowCellsOf(COPY_RUNS.metricLabel[METRIC_KEY.hitRate] ?? '')).toContain('40.00%');
  });

  it('shows a run that predates a metric as absent, not as zero', () => {
    renderScreen(<MetricGrid metrics={{}} benchmarkMetrics={{}} sampleLabel={SAMPLE_LABEL} />);

    const exposureCells = rowCellsOf(COPY_RUNS.metricLabel[METRIC_KEY.exposure] ?? '');
    expect(exposureCells).not.toContain('0.00%');
    expect(exposureCells.filter((text) => text === MISSING_VALUE)).toHaveLength(2);
    expect(
      screen.getAllByLabelText(COPY_RUNS.detail.metricAbsentForRun).length,
    ).toBeGreaterThanOrEqual(1);
  });

  it('explains the benchmark absence as a property of buy and hold', () => {
    renderScreen(
      <MetricGrid
        metrics={{
          [METRIC_KEY.exposure]: 0.112,
          [METRIC_KEY.turnover]: 2,
          [METRIC_KEY.hitRate]: 0.4,
        }}
        benchmarkMetrics={{ [METRIC_KEY.cumulativeReturn]: 0.3 }}
        sampleLabel={SAMPLE_LABEL}
      />,
    );

    const absent = screen.getAllByLabelText(COPY_RUNS.detail.metricAbsentForBenchmark);
    expect(absent.map((cell) => cell.textContent)).toEqual([
      MISSING_VALUE,
      MISSING_VALUE,
      MISSING_VALUE,
    ]);
  });
});
