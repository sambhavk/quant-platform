/**
 * The panes one ticker plot draws, built from the bars and the indicator
 * frame (S-12.1).
 *
 * Three things are decided here rather than in the screen. A layer's colour is
 * keyed by its output name, so the swatch in the layer list and the line in
 * the chart cannot disagree about which colour a layer has. A layer's pane is
 * its own `plot_axis`: anything that reads in rupees is drawn over the price,
 * and every oscillator gets a pane of its own rather than being squeezed onto
 * a shared second axis where a nought-to-one band and a nought-to-hundred one
 * flatten each other. And the frame's values are joined to the bar dates by
 * date rather than by position: the frame covers a shorter span once warmup
 * is trimmed, and a positional read would shift every indicator against price.
 */
import { useMemo } from 'react';
import {
  CLOSE_COLUMN,
  HIGH_COLUMN,
  LOW_COLUMN,
  OPEN_COLUMN,
  PLOT_AXIS_PRICE,
  PRICE_COLOUR_VARIABLE,
  VOLUME_COLUMN,
  colourVariableFor,
  cssVariable,
} from '@/constants/plot';
import type {
  CandlePoint,
  PlotLine,
  PlotLinePoint,
  PlotModel,
  PlotPane,
  VolumePoint,
} from '@/types/chart';
import type { BarSeries, IndicatorFrame, IndicatorRegistryEntry } from '@/types/domain';

const EMPTY_MODEL: PlotModel = {
  candles: [],
  volume: [],
  priceLines: [],
  oscillatorPanes: [],
};

const isNumber = (value: number | undefined): value is number =>
  value !== undefined && Number.isFinite(value);

/**
 * Each registry layer's colour variable, by the column name the frame returns
 * it under. Registry order is the palette order, so a layer keeps its colour
 * between visits.
 */
export const colourVariableByOutputName = (
  layers: readonly IndicatorRegistryEntry[],
): ReadonlyMap<string, string> =>
  new Map(layers.map((entry, index) => [entry.output_name, colourVariableFor(index)]));

/** A session is drawn as a candle only when it has all four prices. */
export const candlesOf = (bars: BarSeries): readonly CandlePoint[] => {
  const open = bars.columns[OPEN_COLUMN] ?? [];
  const high = bars.columns[HIGH_COLUMN] ?? [];
  const low = bars.columns[LOW_COLUMN] ?? [];
  const close = bars.columns[CLOSE_COLUMN] ?? [];
  return bars.dates.flatMap((time, index) => {
    const opened = open[index];
    const highest = high[index];
    const lowest = low[index];
    const closed = close[index];
    if (!isNumber(opened) || !isNumber(highest) || !isNumber(lowest) || !isNumber(closed)) {
      return [];
    }
    return [{ time, open: opened, high: highest, low: lowest, close: closed }];
  });
};

/** Volume rises or falls with the session it belongs to, as the design reads it. */
export const volumeOf = (bars: BarSeries): readonly VolumePoint[] => {
  const open = bars.columns[OPEN_COLUMN] ?? [];
  const close = bars.columns[CLOSE_COLUMN] ?? [];
  const volume = bars.columns[VOLUME_COLUMN] ?? [];
  return bars.dates.flatMap((time, index) => {
    const value = volume[index];
    if (!isNumber(value)) return [];
    const opened = open[index];
    const closed = close[index];
    const isRising = isNumber(opened) && isNumber(closed) ? closed >= opened : true;
    return [{ time, value, isRising }];
  });
};

/** The frame's values at their own dates, with the gaps simply left out. */
export const pointsOf = (
  dates: readonly string[],
  values: readonly number[],
): readonly PlotLinePoint[] =>
  dates.flatMap((time, index) => {
    const value = values[index];
    return isNumber(value) ? [{ time, value }] : [];
  });

const lineOf = (
  column: string,
  values: readonly number[],
  frame: IndicatorFrame,
  entry: IndicatorRegistryEntry | undefined,
  colourVariable: string,
): PlotLine => ({
  key: column,
  label: entry?.label ?? column,
  colourVariable,
  points: pointsOf(frame.dates, values),
});

export interface PlotModelView extends PlotModel {
  colourOf: (outputName: string) => string;
  indicatorCount: number;
}

export const usePlotModel = (
  bars: BarSeries | undefined,
  frame: IndicatorFrame | undefined,
  layers: readonly IndicatorRegistryEntry[],
): PlotModelView =>
  useMemo(() => {
    const colourVariables = colourVariableByOutputName(layers);
    const colourOf = (outputName: string) =>
      cssVariable(colourVariables.get(outputName) ?? PRICE_COLOUR_VARIABLE);
    if (bars === undefined) return { ...EMPTY_MODEL, colourOf, indicatorCount: 0 };

    const priceLines: PlotLine[] = [];
    const oscillatorPanes: PlotPane[] = [];
    if (frame !== undefined) {
      Object.entries(frame.columns).forEach(([column, values]) => {
        const entry = layers.find((one) => one.output_name === column);
        const line = lineOf(
          column,
          values,
          frame,
          entry,
          colourVariables.get(column) ?? PRICE_COLOUR_VARIABLE,
        );
        if (entry?.active_config.plot_axis === PLOT_AXIS_PRICE) {
          priceLines.push(line);
          return;
        }
        oscillatorPanes.push({ key: column, title: line.label, line });
      });
    }
    return {
      candles: candlesOf(bars),
      volume: volumeOf(bars),
      priceLines,
      oscillatorPanes,
      colourOf,
      indicatorCount: priceLines.length + oscillatorPanes.length,
    };
  }, [bars, frame, layers]);
