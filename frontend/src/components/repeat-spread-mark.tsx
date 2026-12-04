/**
 * One trial's repeats, written out and drawn on the scale every row shares.
 *
 * A mean of five repeats hides the thing that decides whether a candidate is
 * worth confirming: whether the repeats agree. A trial whose repeats run
 * `0.08, 0.09, 0.17, 0.01, -0.06` has a positive mean and a negative repeat,
 * and the mean alone cannot say so. The figures are printed, so the data is
 * never mark-only, and the strip beside them is read at a glance.
 *
 * Inline SVG rather than a charting library: this is five ticks and a zero
 * line, and the platform already draws its own axes. The scale is passed in
 * rather than taken per row, because a strip scaled to its own trial would
 * make every trial look equally spread - the whole point is that one row's
 * spread is wider than the next one's.
 *
 * The strip is `aria-hidden`; the sentence beside it states the same thing in
 * words, so the sign and the spread are never only a picture.
 */
import { COPY_ML } from '@/constants/copy-ml';
import { MISSING_VALUE } from '@/constants/formats';

const VIEW_WIDTH = 108;
const VIEW_HEIGHT = 16;
const SIDE_PAD = 3;
const MID_Y = VIEW_HEIGHT / 2;
const TICK_HALF = 5;
const ZERO = 0;
const NO_VALUES = 0;
const HALF = 2;

export interface RepeatExtent {
  low: number;
  high: number;
}

const scoredOf = (values: readonly (number | null)[]): readonly number[] =>
  values.filter((value): value is number => value !== null);

/**
 * The scale the whole table is drawn on. Zero is always inside it, so the
 * zero line is on every strip and a row that never crosses it says so by
 * sitting wholly to one side.
 */
export const repeatExtentOf = (
  groups: readonly (readonly (number | null)[])[],
): RepeatExtent | null => {
  const scored = groups.flatMap((values) => scoredOf(values));
  if (scored.length === NO_VALUES) return null;
  return { low: Math.min(...scored, ZERO), high: Math.max(...scored, ZERO) };
};

const positionOf = (value: number, extent: RepeatExtent): number => {
  const span = extent.high - extent.low;
  if (span === ZERO) return VIEW_WIDTH / HALF;
  const plot = VIEW_WIDTH - SIDE_PAD * HALF;
  return SIDE_PAD + ((value - extent.low) / span) * plot;
};

const figureClassOf = (value: number | null): string => {
  if (value === null) return 'repeat absent';
  return value < ZERO ? 'repeat neg' : 'repeat';
};

const tickClassOf = (value: number): string => (value < ZERO ? 'tick neg' : 'tick');

interface RepeatSpreadMarkProps {
  values: readonly (number | null)[];
  extent: RepeatExtent;
  /** The same formatter the mean cell uses, so a repeat and the mean compare. */
  formatValue: (value: number | null) => string;
}

export const RepeatSpreadMark = ({ values, extent, formatValue }: RepeatSpreadMarkProps) => {
  const scored = scoredOf(values);
  if (scored.length === NO_VALUES) return <span>{MISSING_VALUE}</span>;

  const low = Math.min(...scored);
  const high = Math.max(...scored);
  const crossesZero = low < ZERO && high > ZERO;
  const missingCount = values.length - scored.length;

  return (
    <div className="repeats">
      <svg
        className={crossesZero ? 'spread cross' : 'spread'}
        width={VIEW_WIDTH}
        height={VIEW_HEIGHT}
        viewBox={`0 0 ${String(VIEW_WIDTH)} ${String(VIEW_HEIGHT)}`}
        aria-hidden="true"
        focusable="false"
      >
        <line
          className="span"
          x1={positionOf(low, extent)}
          x2={positionOf(high, extent)}
          y1={MID_Y}
          y2={MID_Y}
        />
        <line
          className="zero"
          x1={positionOf(ZERO, extent)}
          x2={positionOf(ZERO, extent)}
          y1={ZERO}
          y2={VIEW_HEIGHT}
        />
        {values.map((value, index) =>
          value === null ? null : (
            <line
              className={tickClassOf(value)}
              key={`tick-${String(index)}`}
              x1={positionOf(value, extent)}
              x2={positionOf(value, extent)}
              y1={MID_Y - TICK_HALF}
              y2={MID_Y + TICK_HALF}
            />
          ),
        )}
      </svg>
      <span className="figures">
        {values.map((value, index) => (
          <span className={figureClassOf(value)} key={`repeat-${String(index)}`}>
            {formatValue(value)}
          </span>
        ))}
      </span>
      <span className="visually-hidden">
        {COPY_ML.trials.repeatSummary(
          values.length,
          formatValue(low),
          formatValue(high),
          crossesZero,
          missingCount,
        )}
      </span>
    </div>
  );
};
