/**
 * The periods a saved version was configured with (S-12.5, S-25.2 G-4).
 *
 * The ribbon below this panel draws a split being designed; this states the
 * one that was accepted. They are different claims: a version stores where
 * training and validation end and nothing else, so the span a preview is
 * planned over cannot be recovered from it, and a screen that redrew the
 * ribbon from these four dates would be inventing the test window's far edge.
 *
 * Which is also why the test row names no dates. The test period belongs to
 * the run that reads it, and it stays sealed until a model is confirmed, so
 * the planned session counts are stated for the two named windows only.
 *
 * Each row states the range, then its session count, then what the window is
 * for, as separate definitions so the three read as three lines rather than
 * running together on one.
 */
import { COPY_ML } from '@/constants/copy-ml';
import { formatCount, MISSING_VALUE } from '@/constants/formats';
import type { PeriodSet, PeriodWindow, StrategyVersion } from '@/types/domain';

interface SavedPeriodsPanelProps {
  version: StrategyVersion;
  planned: PeriodSet | null;
}

interface SavedWindow {
  name: string;
  startDate: string | null | undefined;
  endDate: string | null | undefined;
  legend: string;
  plannedWindow: PeriodWindow | null;
}

const dateRange = (window: SavedWindow): string =>
  window.startDate === null ||
  window.startDate === undefined ||
  window.endDate === null ||
  window.endDate === undefined
    ? MISSING_VALUE
    : COPY_ML.saved.range(window.startDate, window.endDate);

const sessionCount = (window: SavedWindow): string | null =>
  window.plannedWindow === null
    ? null
    : COPY_ML.saved.sessions(formatCount(window.plannedWindow.session_count));

export const SavedPeriodsPanel = ({ version, planned }: SavedPeriodsPanelProps) => {
  const windows: readonly SavedWindow[] = [
    {
      name: COPY_ML.periods.trainingName,
      startDate: version.training_start,
      endDate: version.training_end,
      legend: COPY_ML.periods.trainingLegend,
      plannedWindow: planned === null ? null : planned.training,
    },
    {
      name: COPY_ML.periods.validationName,
      startDate: version.validation_start,
      endDate: version.validation_end,
      legend: COPY_ML.periods.validationLegend,
      plannedWindow: planned === null ? null : planned.validation,
    },
  ];

  return (
    <div className="panel">
      <header>
        <h2>{COPY_ML.saved.title(version.version_number)}</h2>
        <p>{COPY_ML.saved.subtitle}</p>
      </header>
      <div className="body stack">
        <dl className="readout">
          {windows.map((window) => {
            const sessions = sessionCount(window);
            return (
              <div key={window.name}>
                <dt>{window.name}</dt>
                <dd>{dateRange(window)}</dd>
                {sessions !== null && (
                  <dd>
                    <small>{sessions}</small>
                  </dd>
                )}
                <dd>
                  <small>{window.legend}</small>
                </dd>
              </div>
            );
          })}
          <div>
            <dt>{COPY_ML.periods.testName}</dt>
            <dd>{COPY_ML.saved.testSealed}</dd>
            <dd>
              <small>{COPY_ML.periods.testLegend}</small>
            </dd>
          </div>
        </dl>
        <p className="note sealnote">{COPY_ML.saved.note}</p>
      </div>
    </div>
  );
};
