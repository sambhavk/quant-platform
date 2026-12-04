/**
 * One search's trials, read as a step inside that search.
 *
 * A dialog rather than a panel on the tab, because a trial table is about one
 * search and the tab is about all of them: shown inline it was always the last
 * search's table, which is what made every earlier search look like it had no
 * trials. Opening a search is what asks for them, and confirming one of them
 * is the next step, so the gate is reached from in here.
 *
 * The card, the backdrop and the keyboard are `ModalDialog`'s; this file is
 * only what the dialog holds. The heading names the search, so a screen reader
 * hears which measurement was opened rather than "dialog".
 */
import { Link } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { ModalDialog } from '@/components/modal-dialog';
import { TrialTable } from '@/components/trial-table';
import { COPY_ML } from '@/constants/copy-ml';
import { NO_ITEMS } from '@/constants/config';
import { formatCount } from '@/constants/formats';
import { useSearchConfiguration } from '@/hooks/use-search-configuration';
import type { SearchRunDetail } from '@/types/domain';

interface TrialsDialogProps {
  searchRunId: number;
  detail: SearchRunDetail | undefined;
  isPending: boolean;
  error: unknown;
  isScoring: boolean;
  confirmPath: string;
  onRetry: () => void;
  onClose: () => void;
}

export const TrialsDialog = ({
  searchRunId,
  detail,
  isPending,
  error,
  isScoring,
  confirmPath,
  onRetry,
  onClose,
}: TrialsDialogProps) => {
  const configuration = useSearchConfiguration(detail);

  return (
    <ModalDialog
      title={COPY_ML.search.selected(searchRunId)}
      subtitle={
        detail === undefined
          ? COPY_ML.trials.subtitle
          : COPY_ML.trials.dialogSubtitle(detail.search_key, detail.objective_key)
      }
      onClose={onClose}
      footer={
        <>
          <span className="left">
            {isScoring ? COPY_ML.search.confirmBlockedHint : COPY_ML.trials.confirmLead}
          </span>
          <button type="button" className="btn" onClick={onClose}>
            {COPY_ML.trials.close}
          </button>
          {isScoring || detail === undefined ? (
            <button type="button" className="btn primary" disabled>
              {COPY_ML.search.confirm}
            </button>
          ) : (
            <Link className="btn primary" to={confirmPath}>
              {COPY_ML.search.confirm}
            </Link>
          )}
        </>
      }
    >
      <AsyncSection
        isPending={isPending}
        error={error}
        data={detail}
        isEmpty={(found) =>
          found.trials.length === NO_ITEMS && found.candidate_count === NO_ITEMS
        }
        emptyMessage={COPY_ML.trials.empty}
        onRetry={onRetry}
      >
        {(found) => (
          <div className="stack">
            {/* What produced these trials, above the trials themselves: the
                table is only readable against the grid it came from. */}
            {configuration === undefined ? null : (
              <div className="stack">
                <p className="hint">{COPY_ML.trials.configTitle}</p>
                {configuration.axes.length === NO_ITEMS ? (
                  <p className="note">{COPY_ML.trials.gridEmpty}</p>
                ) : (
                  <div className="row even">
                    {configuration.axes.map((axis) => (
                      <div className="field" key={axis.name}>
                        <span className="hint">{axis.label}</span>
                        <span className="num">{axis.valueText}</span>
                      </div>
                    ))}
                  </div>
                )}
                <div className="row even">
                  <div className="field">
                    <span className="hint">{COPY_ML.trials.candidateCountLabel}</span>
                    <span className="num">{formatCount(configuration.candidateCount)}</span>
                  </div>
                  <div className="field">
                    <span className="hint">{COPY_ML.trials.repeatCountLabel}</span>
                    <span className="num">{formatCount(configuration.repeatCount)}</span>
                  </div>
                  <div className="field">
                    <span className="hint">{COPY_ML.trials.totalFitLabel}</span>
                    <span className="num">{formatCount(configuration.totalFitCount)}</span>
                  </div>
                </div>
                <p className="note">{COPY_ML.trials.configNote}</p>
              </div>
            )}
            <TrialTable
              trials={found.trials}
              candidateCount={found.candidate_count}
              standardErrorMultiple={found.standard_error_multiple}
              objectiveKey={found.objective_key}
            />
          </div>
        )}
      </AsyncSection>
    </ModalDialog>
  );
};
