/**
 * The three CSV downloads a run offers (S-14, S-24.16).
 *
 * Anchors rather than buttons, and a URL rather than a request: the export is
 * a file the browser saves itself, so fetching it would only mean holding a
 * whole run's trades in memory to hand them straight back to a download.
 */
import { COPY_RUNS, EXPORT_DATASET, EXPORT_FORMAT_CSV } from '@/constants/copy-runs';
import { runExportUrl } from '@/services/run-service';

const DATASETS: readonly string[] = [
  EXPORT_DATASET.metrics,
  EXPORT_DATASET.equityCurve,
  EXPORT_DATASET.trades,
];

interface ExportMenuProps {
  runId: number;
}

export const ExportMenu = ({ runId }: ExportMenuProps) => (
  <>
    {DATASETS.map((dataset) => (
      <a key={dataset} className="btn" href={runExportUrl(runId, dataset, EXPORT_FORMAT_CSV)}>
        {COPY_RUNS.exportMenu.datasetLabel[dataset] ?? dataset}
      </a>
    ))}
  </>
);
