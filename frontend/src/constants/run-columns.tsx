/**
 * The columns a builder's "runs of this strategy" table shows (S-12.4).
 *
 * Both builders print the same row, so the column list is declared once: a run
 * names the version and the period it covered, which is what stops two Sharpe
 * ratios being compared across different claims.
 */
import { Link } from 'react-router-dom';
import { COPY_BUILDER } from '@/constants/copy-builder';
import { METRIC_KEY } from '@/constants/copy-runs';
import {
  MISSING_VALUE,
  formatMoment,
  formatRange,
  formatRatio,
  formatSignedPercent,
} from '@/constants/formats';
import { runPath } from '@/constants/routes';
import type { TableColumn } from '@/components/data-table';
import type { RunSummary } from '@/types/domain';

const versionLabel = (row: RunSummary): string =>
  row.version_number === null || row.version_number === undefined
    ? MISSING_VALUE
    : COPY_BUILDER.versionLabel(row.version_number);

export const RUN_COLUMNS: readonly TableColumn<RunSummary>[] = [
  {
    header: COPY_BUILDER.run.columns.run,
    render: (row) => <Link to={runPath(row.id)}>{String(row.id)}</Link>,
  },
  { header: COPY_BUILDER.run.columns.version, align: 'key', render: versionLabel },
  {
    header: COPY_BUILDER.run.columns.range,
    align: 'key',
    render: (row) => formatRange(row.start_date, row.end_date),
  },
  { header: COPY_BUILDER.run.columns.period, align: 'key', render: (row) => row.period },
  {
    header: COPY_BUILDER.run.columns.return,
    align: 'number',
    render: (row) => formatSignedPercent(row.metrics[METRIC_KEY.cumulativeReturn]),
  },
  {
    header: COPY_BUILDER.run.columns.sharpe,
    align: 'number',
    render: (row) => formatRatio(row.metrics[METRIC_KEY.sharpeRatio]),
  },
  {
    header: COPY_BUILDER.run.columns.finished,
    align: 'key',
    render: (row) => formatMoment(row.created_at),
  },
];
