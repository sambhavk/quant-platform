/**
 * What the plot screen hands the chart, and what the crosshair says about it.
 *
 * These are the parts of the ticker plot a canvas cannot be asked about: a
 * session with a missing price must not become a candle, an indicator must
 * land on its own date rather than on the bar that happens to share its
 * index, and the readout must name the session under the crosshair.
 */
import { describe, expect, it } from 'vitest';
import { candlesOf, pointsOf, volumeOf } from '@/hooks/use-plot-model';
import { readoutsOf } from '@/hooks/use-plot-readout';
import type { PaneReadout, PlotModel } from '@/types/chart';
import type { BarSeries } from '@/types/domain';

const SYMBOL = 'TCS';
const PRICE_TITLE = 'TCS · daily';
const FIRST_DATE = '2026-01-01';
const SECOND_DATE = '2026-01-02';
const THIRD_DATE = '2026-01-05';
const PRICE_PANE_INDEX = 0;
const OSCILLATOR_PANE_INDEX = 1;

/** One pane's figures as a person reads them off it: `O 110.00`, `Vol 2,000`. */
const written = (readouts: readonly PaneReadout[], paneIndex: number): readonly string[] =>
  (readouts[paneIndex]?.values ?? []).map((value) => `${value.label} ${value.value}`.trim());

const bars: BarSeries = {
  symbol: SYMBOL,
  dates: [FIRST_DATE, SECOND_DATE, THIRD_DATE],
  columns: {
    open: [100, 110, 120],
    high: [105, 115, 125],
    low: [99, 109, 119],
    close: [104, 109, 124],
    volume: [1000, 2000, 3000],
  },
};

describe('candlesOf', () => {
  it('draws one candle per session', () => {
    expect(candlesOf(bars)).toHaveLength(bars.dates.length);
    expect(candlesOf(bars)[0]).toEqual({
      time: FIRST_DATE,
      open: 100,
      high: 105,
      low: 99,
      close: 104,
    });
  });

  it('leaves out a session that is missing one of its four prices', () => {
    const holed: BarSeries = { ...bars, columns: { ...bars.columns, high: [105, 115] } };

    expect(candlesOf(holed).map((candle) => candle.time)).toEqual([FIRST_DATE, SECOND_DATE]);
  });
});

describe('volumeOf', () => {
  it('marks a session that closed below its open as falling', () => {
    expect(volumeOf(bars).map((point) => point.isRising)).toEqual([true, false, true]);
  });
});

describe('pointsOf', () => {
  it('keeps each value on its own date and drops the gaps', () => {
    expect(pointsOf([FIRST_DATE, SECOND_DATE], [Number.NaN, 0.5])).toEqual([
      { time: SECOND_DATE, value: 0.5 },
    ]);
  });
});

describe('readoutsOf', () => {
  const model: PlotModel = {
    candles: candlesOf(bars),
    volume: volumeOf(bars),
    priceLines: [],
    oscillatorPanes: [
      {
        key: 'bb_percent_b',
        title: 'Bollinger %B',
        line: {
          key: 'bb_percent_b',
          label: 'Bollinger %B',
          colourVariable: '--signal',
          points: [
            { time: FIRST_DATE, value: 0.2 },
            { time: THIRD_DATE, value: 0.8 },
          ],
        },
      },
    ],
  };

  it('reads every pane at the session under the crosshair', () => {
    const readouts = readoutsOf(model, PRICE_TITLE, SECOND_DATE);

    expect(readouts[PRICE_PANE_INDEX]?.title).toBe(PRICE_TITLE);
    expect(written(readouts, PRICE_PANE_INDEX)).toEqual([
      'O 110.00',
      'H 115.00',
      'L 109.00',
      'C 109.00',
      'Vol 2,000',
    ]);
    expect(readouts[OSCILLATOR_PANE_INDEX]?.title).toBe('Bollinger %B');
  });

  it('says nothing rather than the wrong thing where a pane has no value', () => {
    const readouts = readoutsOf(model, PRICE_TITLE, SECOND_DATE);

    expect(written(readouts, OSCILLATOR_PANE_INDEX)).toEqual(['—']);
  });

  it('falls back to the last session when nothing is hovered', () => {
    const readouts = readoutsOf(model, PRICE_TITLE, null);

    expect(written(readouts, OSCILLATOR_PANE_INDEX)).toEqual(['0.80']);
  });
});
