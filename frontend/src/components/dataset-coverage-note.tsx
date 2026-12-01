/**
 * The one sentence that says how much data a run's window already holds, and
 * what is still to be fetched. Both builder screens render it, so the wording
 * lives in one place rather than being re-typed per screen.
 */
import { COPY_BUILDER } from '@/constants/copy-builder';
import { formatCount } from '@/constants/formats';
import type { BarFetchPlan } from '@/types/domain';

interface DatasetCoverageNoteProps {
  plan: BarFetchPlan;
}

export const DatasetCoverageNote = ({ plan }: DatasetCoverageNoteProps) => (
  <p className="note">
    {formatCount(plan.session_count)} {COPY_BUILDER.run.planPrefix}{' '}
    {plan.is_fetch_required
      ? COPY_BUILDER.run.planMissing(plan.missing_count, plan.fetch_start)
      : COPY_BUILDER.run.planHeld}
  </p>
);
