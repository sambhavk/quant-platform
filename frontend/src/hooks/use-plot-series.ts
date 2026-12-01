/**
 * The curves one plot pane draws, built from the bars and the indicator frame
 * (S-12.1).
 *
 * Two things are decided here rather than in the screen. A layer's colour is
 * keyed by its output name, so the swatch in the layer list and the line in
 * the chart cannot disagree about which colour a layer has. And the frame's
 * values are joined onto the bar dates by date rather than by position: the
 * frame may cover a shorter span than the bars once warmup is trimmed, and a
 * positional read would shift every indicator against price.
 */
import { useMemo } from 'react';
import type { ChartSeries } from '@/types/chart';
import { COPY } from '@/constants/copy';
import {
  CLOSE_COLUMN,
  PLOT_AXIS_PRICE,
  PRICE_COLOUR,
  PRICE_LAYER_KEY,
  colourFor,
} from '@/constants/plot';
import type { BarSeries, IndicatorFrame, IndicatorRegistryEntry } from '@/types/domain';

const NO_VALUE = null;

/**
 * Each registry layer's colour, by the column name the frame returns it
 * under. Registry order is the palette order, so a layer keeps its colour
 * between visits.
 */
export const colourByOutputName = (
  layers: readonly IndicatorRegistryEntry[],
): ReadonlyMap<string, string> =>
  new Map(layers.map((entry, index) => [entry.output_name, colourFor(index)]));

/** The frame's values at the bars' own dates, with a gap wherever it has none. */
export const alignValuesToDates = (
  barDates: readonly string[],
  frameDates: readonly string[],
  values: readonly number[],
): readonly (number | null)[] => {
  const valueByDate = new Map<string, number>();
  frameDates.forEach((date, index) => {
    const value = values[index];
    if (value !== undefined) valueByDate.set(date, value);
  });
  return barDates.map((date) => valueByDate.get(date) ?? NO_VALUE);
};

export interface PlotSeriesView {
  series: readonly ChartSeries[];
  colourOf: (outputName: string) => string;
  indicatorCount: number;
}

export const usePlotSeries = (
  bars: BarSeries | undefined,
  frame: IndicatorFrame | undefined,
  layers: readonly IndicatorRegistryEntry[],
): PlotSeriesView =>
  useMemo(() => {
    const colours = colourByOutputName(layers);
    const colourOf = (outputName: string) => colours.get(outputName) ?? PRICE_COLOUR;
    if (bars === undefined) return { series: [], colourOf, indicatorCount: 0 };

    const price: ChartSeries = {
      key: PRICE_LAYER_KEY,
      label: COPY.plot.priceAxis,
      colour: PRICE_COLOUR,
      axis: 'left',
      values: bars.columns[CLOSE_COLUMN] ?? [],
    };
    const indicatorCurves: ChartSeries[] =
      frame === undefined
        ? []
        : Object.entries(frame.columns).map(([column, values]) => {
            const entry = layers.find((one) => one.output_name === column);
            return {
              key: column,
              label: entry?.label ?? column,
              colour: colourOf(column),
              axis: entry?.active_config.plot_axis === PLOT_AXIS_PRICE ? 'left' : 'right',
              values: alignValuesToDates(bars.dates, frame.dates, values),
            };
          });
    return {
      series: [price, ...indicatorCurves],
      colourOf,
      indicatorCount: indicatorCurves.length,
    };
  }, [bars, frame, layers]);
