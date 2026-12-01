/**
 * One search's trials, read as a step inside that search (S-12.9).
 *
 * A dialog rather than a panel on the tab, because a trial table is about one
 * search and the tab is about all of them: shown inline it was always the last
 * search's table, which is what made every earlier search look like it had no
 * trials. Opening a search is what asks for them, and confirming one of them
 * is the next step, so the gate is reached from in here.
 *
 * Escape or a click outside closes it, and the heading names the search, so a
 * screen reader hears which measurement was opened rather than "dialog". It is
 * the gate's card without the gate's tint: this one only reads a measurement,
 * and the sealed-write colouring belongs to the write.
 */
import { useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { TrialTable } from '@/components/trial-table';
import { COPY_ML } from '@/constants/copy-ml';
import { NO_ITEMS } from '@/constants/config';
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

const DIALOG_HEADING_ID = 'trials-h';
const ESCAPE_KEY = 'Escape';
const NOT_IN_TAB_ORDER = -1;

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
  const card = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const close = (event: KeyboardEvent) => {
      if (event.key === ESCAPE_KEY) onClose();
    };
    window.addEventListener('keydown', close);
    return () => {
      window.removeEventListener('keydown', close);
    };
  }, [onClose]);

  /** Focus moves into the dialog, so the keyboard is inside what just opened. */
  useEffect(() => {
    card.current?.focus();
  }, []);

  return (
    /* The backdrop closes on its own clicks and not on the card's, which is
       what the stopped propagation below is for. */
    <div
      className="modal"
      role="presentation"
      onClick={() => {
        onClose();
      }}
    >
      <div
        className="gate plain"
        role="dialog"
        aria-modal="true"
        aria-labelledby={DIALOG_HEADING_ID}
        tabIndex={NOT_IN_TAB_ORDER}
        ref={card}
        onClick={(event) => {
          event.stopPropagation();
        }}
      >
        <header>
          <h2 id={DIALOG_HEADING_ID}>{COPY_ML.search.selected(searchRunId)}</h2>
          <p>
            {detail === undefined
              ? COPY_ML.trials.subtitle
              : COPY_ML.trials.dialogSubtitle(detail.search_key, detail.objective_key)}
          </p>
        </header>
        <div className="body">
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
              <TrialTable
                trials={found.trials}
                candidateCount={found.candidate_count}
                standardErrorMultiple={found.standard_error_multiple}
              />
            )}
          </AsyncSection>
        </div>
        <footer>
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
        </footer>
      </div>
    </div>
  );
};
