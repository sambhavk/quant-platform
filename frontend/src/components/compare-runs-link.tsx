/**
 * The one button that takes a strategy's runs straight to the Compare plot
 * (S-12.8).
 *
 * The builders have no row selection, so the runs are the ones the table
 * above already shows first - at most the four Compare will put on one pane.
 * Fewer than two runs is not a comparison, so the button says so instead of
 * opening a screen with nothing on it.
 */
import { Link } from 'react-router-dom';
import { MAX_COMPARISON_RUNS, MIN_COMPARISON_RUNS } from '@/constants/config';
import { COPY_RUNS } from '@/constants/copy-runs';
import { comparePath } from '@/constants/routes';
import type { RunSummary } from '@/types/domain';

interface CompareRunsLinkProps {
  runs: readonly RunSummary[];
  label: string;
}

export const CompareRunsLink = ({ runs, label }: CompareRunsLinkProps) => {
  const plotted = runs.slice(0, MAX_COMPARISON_RUNS);

  if (plotted.length < MIN_COMPARISON_RUNS) {
    return (
      <button type="button" className="btn" disabled title={COPY_RUNS.list.compareNeedsTwo}>
        {label}
      </button>
    );
  }

  return (
    <Link
      className="btn"
      to={comparePath(plotted.map((run) => run.id))}
      title={COPY_RUNS.list.compareTopHint(plotted.length)}
    >
      {label}
    </Link>
  );
};
