/**
 * The Strategies table's "Can it run?" answer (S-25.2 G-3).
 *
 * A dot and a word, not a dot alone: colour is never the only signal. The four
 * states are the backend's own, so a new one would show as itself rather than
 * as a silent blank.
 */
import { COPY } from '@/constants/copy';

const CHIP_CLASS: Record<string, string> = {
  ready: 'chip ok',
  searching: 'chip run',
  needs_model: 'chip warn',
  draft_only: 'chip warn',
};

const RUNNABILITY_COPY: Record<string, string> = COPY.strategies.runnability;

interface RunnabilityChipProps {
  runnability: string;
}

export const RunnabilityChip = ({ runnability }: RunnabilityChipProps) => (
  <span className={CHIP_CLASS[runnability] ?? 'chip'}>
    <i className="dot" />
    {RUNNABILITY_COPY[runnability] ?? runnability}
  </span>
);
