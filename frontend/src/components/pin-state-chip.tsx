/**
 * Whether a version's pinned indicator configurations are still the active
 * ones (S-25.2 G-3). Null when the version pins none: there is nothing for the
 * badge to be behind.
 */
import { COPY } from '@/constants/copy';

interface PinStateChipProps {
  pinState: string | null | undefined;
}

const CURRENT = 'current';

export const PinStateChip = ({ pinState }: PinStateChipProps) => {
  if (pinState === null || pinState === undefined) return <span className="k">—</span>;
  const isCurrent = pinState === CURRENT;
  return (
    <span className={isCurrent ? 'chip ok' : 'chip warn'}>
      {isCurrent ? COPY.indicators.current : COPY.indicators.behindActive}
    </span>
  );
};
