/**
 * Previous, Next and what is on screen (S-12).
 *
 * Both paged tables - the Runs list and a run's fills - stepped through their
 * pages with their own copy of these two buttons and the same floor-at-zero
 * arithmetic. One component, so a page cannot step past the end on one screen
 * and stop correctly on the other.
 */
import { DEFAULT_PAGE_SIZE, FIRST_PAGE_OFFSET } from '@/constants/config';
import { COPY_RUNS } from '@/constants/copy-runs';

interface PaginationBarProps {
  offset: number;
  shown: number;
  total: number;
  onOffsetChange: (offset: number) => void;
  /** How this table counts what it shows: `12 of 240 runs`, or fills. */
  label: (shown: number, total: number) => string;
  pageSize?: number;
}

export const PaginationBar = ({
  offset,
  shown,
  total,
  onOffsetChange,
  label,
  pageSize = DEFAULT_PAGE_SIZE,
}: PaginationBarProps) => (
  <div className="body acts">
    <button
      type="button"
      className="btn quiet"
      disabled={offset === FIRST_PAGE_OFFSET}
      onClick={() => {
        onOffsetChange(Math.max(FIRST_PAGE_OFFSET, offset - pageSize));
      }}
    >
      {COPY_RUNS.detail.previousPage}
    </button>
    <button
      type="button"
      className="btn quiet"
      disabled={offset + pageSize >= total}
      onClick={() => {
        onOffsetChange(offset + pageSize);
      }}
    >
      {COPY_RUNS.detail.nextPage}
    </button>
    <p className="hint">{label(offset + shown, total)}</p>
  </div>
);
